"""W05 real-image benchmark. Stages run in separate processes to release VRAM."""
import argparse
import copy
import hashlib
import io
import json
from pathlib import Path
import time
from PIL import Image
from autonomous_storybook_v21 import safe_read
from run_real_image_qa import read_json,save
from semantic_qa import canonical_sha,compare_page,evaluate,repair_drafts,UNKNOWN,parse_answer
from scene_quality_protocol import (compile_protocol,material_from_calls,text_material,consensus,
                                    crop_box,review_queue,calibration_partition,observation_jobs)

ROOT=Path(__file__).resolve().parent
BASE=ROOT/'EVIDENCE/w04_real_image_quality'


def setup(args):
    output=Path(args.output);output.mkdir(parents=True,exist_ok=True)
    manifest=read_json(BASE/'verified-inputs.json')
    baseline=read_json(BASE/'checkpoint.json')
    # Reuse the W04 verified lineage; do not rerun archive discovery/intake.
    specs=manifest['images']
    def load(key):
        raw=safe_read(Path(args.images)/(key+'.png'))
        if hashlib.sha256(raw).hexdigest()!=specs[key]['sha256']:raise ValueError('W04 input bytes changed')
        with Image.open(io.BytesIO(raw)) as image:return image.convert('RGB')
    return output,manifest,baseline,load


def run_stage(args):
    output,manifest,baseline,load=setup(args);target=output/args.stage
    specs=manifest['images']
    if target.exists():raise ValueError('Fresh stage directory required; prior attempts preserved')
    target.mkdir();started=time.perf_counter()
    report={'stage':args.stage,'status':'RUNNING','production':'NOT_READY','paid_api_calls':0,
            'new_image_generations':0,'image_attempts':20,'image_attempt_limit':20,
            'source_sha256':{n:hashlib.sha256((ROOT/n).read_bytes()).hexdigest() for n in
                ('scene_quality_protocol.py','local_quality_models.py','run_multimodel_quality.py')}}
    model=None
    try:
        from local_quality_models import CropMoondream,Florence,Dino
        locks=read_json(ROOT/'samples/w05_model_locks.json')
        if args.stage=='moon':
            model=CropMoondream(args.moon_model,read_json(ROOT/'samples/w04_moondream2_lock.json'),args.cache)
            config=read_json(args.protocol)
            contract=read_json(ROOT/'samples/scene_contract_paper_bird_v1.json')['contract']
            entities=observation_jobs(compile_protocol(contract,config['neutral_descriptors']),config['observation_objects'])
            save(target/'observer-jobs.json',{'entities':entities,'sha256':canonical_sha(entities)})
            for key in specs:
                with load(key) as image:row=model.targeted(image,entities if key not in ('master','angle') else {})
                save(target/(key+'.json'),row|{'image_sha256':specs[key]['sha256'],'blind':True})
                print(json.dumps({'stage':args.stage,'image':key,'seconds':round(row['seconds'],3)}),flush=True)
        elif args.stage=='florence':
            model=Florence(Path(args.florence_model),locks['Florence-2-base'],args.cache)
            for key in specs:
                began=time.perf_counter();row={}
                with load(key) as image:
                    row['caption']=model.observe(image);row['objects']=model.observe(image,'<OD>')
                    if key not in ('master','angle'):
                        moon=read_json(output/'moon'/(key+'.json'));regions=moon['entities']['object_paper_bird']['regions']
                        row['bird_crops']=[]
                        for region in regions:
                            with image.crop(region['box']) as crop:caption=model.observe(crop)
                            row['bird_crops'].append({'box':region['box'],'caption':caption})
                row.update(seconds=time.perf_counter()-began,image_sha256=specs[key]['sha256'],blind=True)
                save(target/(key+'.json'),row)
                print(json.dumps({'stage':args.stage,'image':key,'seconds':round(row['seconds'],3)}),flush=True)
        elif args.stage=='dino':
            model=Dino(Path(args.dino_model),locks['dinov2-small'],args.cache)
            for key in specs:
                began=time.perf_counter();moon=read_json(output/'moon'/(key+'.json'))
                person=read_json(BASE/'observations'/(key+'-observation.json'))['calls']['person_detection']['boxes']
                with load(key) as image:
                    regions=character_regions(person,moon['face_boxes'],image.size)
                    embeddings={}
                    for part,box in regions.items():
                        with image.crop(box) as crop:embeddings[part]=model.embedding(crop)
                    row={'regions':regions,'embeddings':embeddings,'seconds':time.perf_counter()-began,
                         'identity':UNKNOWN,'image_sha256':specs[key]['sha256']}
                save(target/(key+'.json'),row)
                print(json.dumps({'stage':args.stage,'image':key,'seconds':round(row['seconds'],3)}),flush=True)
        report.update(status='COMPLETE_EXPERIMENT',resources=model.resources(),
            model_load_seconds=model.load_seconds,real_images_processed=len(specs))
    except Exception as error:
        report.update(status='BLOCKED',reason_class=type(error).__name__,reason=str(error)[:600])
    report['wall_seconds']=time.perf_counter()-started
    save(target/'stage.json',report)
    print(json.dumps(report),flush=True)
    return 0 if report['status']=='COMPLETE_EXPERIMENT' else 2


def character_regions(people,faces,size):
    def biggest(boxes):
        valid=[]
        for box in boxes[:5] if isinstance(boxes,list) else []:
            try:valid.append(crop_box(box,size,padding=0))
            except ValueError:continue
        return max(valid,key=lambda b:(b[2]-b[0])*(b[3]-b[1])) if valid else None
    person=biggest(people);face=biggest(faces);result={}
    if person:
        x,y,X,Y=person;h=Y-y
        result['body']=person
        result['clothing']=[x,int(y+h*.3),X,int(y+h*.75)]
    if face:
        result['face']=face
        x,y,X,Y=face;dx=int((X-x)*.35);dy=int((Y-y)*.5)
        result['hair_context']=[max(0,x-dx),max(0,y-dy),min(size[0],X+dx),Y]
    return result


def tape_value(entity):
    from semantic_qa import parse_answer
    regions=entity['regions'];votes=[parse_answer('adhesive_tape',r['calls']['tape']['answer']) for r in regions]
    if 'YES' in votes:return 'YES'
    if len(regions)==4 and all(r['source']=='FIXED_OVERLAPPING_TILE' for r in regions) and all(v=='NO' for v in votes):return 'NO'
    return UNKNOWN


def character_comparison(output,keys):
    import math
    refs={key:read_json(output/'dino'/(key+'.json')) for key in ('master','angle')}
    rows=[]
    for key in keys:
        row=read_json(output/'dino'/(key+'.json'))
        comparisons={}
        for part,vector in row['embeddings'].items():
            comparisons[part]={reference:sum(a*b for a,b in zip(vector,ref['embeddings'][part]))
                for reference,ref in refs.items() if part in ref['embeddings']}
        body=row['regions'].get('body');face=row['regions'].get('face')
        rows.append({'image':key,'cosine_to_approved_references':comparisons,'regions':row['regions'],
            'body_box_height_width_ratio':(body[3]-body[1])/(body[2]-body[0]) if body else UNKNOWN,
            'face_height_to_body_height':(face[3]-face[1])/(body[3]-body[1]) if face and body else UNKNOWN,
            'identity':UNKNOWN,'calibrated':False,'region_semantics':'Approximate detector face and geometric clothing/hair regions; not anatomical validation.'})
    return rows


def make_report(args):
    output,manifest,baseline,load=setup(args)
    destination=output/'reports'/args.report_id
    if destination.exists():raise ValueError('Prior report preserved; use a fresh report ID')
    destination.mkdir(parents=True)
    stages={s:read_json(output/s/'stage.json') for s in ('moon','florence','dino')}
    if any(r['status']!='COMPLETE_EXPERIMENT' for r in stages.values()):
        save(destination/'checkpoint.json',{'status':'BLOCKED','stages':stages,'production':'NOT_READY'});return 2
    template=read_json(ROOT/'samples/scene_contract_paper_bird_v1.json')
    protocol=read_json(ROOT/'samples/w04_naran_protocol.json')
    contract=template['contract'];contract['plan_sha256']=protocol['plan_sha256']
    if canonical_sha(contract)!=baseline['scene_contract_sha256']:raise ValueError('W04 experimental contract changed')
    compiled=compile_protocol(contract,read_json(args.protocol)['neutral_descriptors'])
    save(destination/'general-protocol.json',compiled)
    variants={name:copy.deepcopy(baseline['values']) for name in ('crop_enhanced','multi_model')}
    material_rows=[]
    for key in manifest['images']:
        if key in ('master','angle'):continue
        moon=read_json(output/'moon'/(key+'.json'));florence=read_json(output/'florence'/(key+'.json'))
        md_votes=[material_from_calls(r['calls']) for r in moon['entities']['object_paper_bird']['regions']]
        md=consensus(md_votes)
        f_votes=[text_material(r['caption']['answer']) for r in florence['bird_crops']]
        fl=consensus(f_votes)
        variants['crop_enhanced'][key]['bird_material']=md
        variants['multi_model'][key]['bird_material']=consensus([md,fl])
        tape=tape_value(moon['entities']['object_tape'])
        for values in variants.values():values[key]['adhesive_tape']=tape
        material_rows.append({'page_id':key,'baseline':baseline['values'][key]['bird_material'],
            'crop_moondream':md,'florence_crop':fl,'ensemble':consensus([md,fl]),
            'model_disagreement':md!=UNKNOWN and fl!=UNKNOWN and md!=fl,
            'dino_vote':UNKNOWN,'dino_scope':'No material classifier or labels fitted.'})
    cases=read_json(ROOT/'samples/w04_naran_human_cases.json')['cases']
    metrics={'baseline':baseline['evaluation']};comparisons={}
    for name,values in variants.items():
        rows=[compare_page(p,contract,values[p['page_id']],protocol['semantic_ids']) for p in contract['pages']]
        cover=values['cover']['bird_material'];control={('cover','bird_material'):UNKNOWN if cover==UNKNOWN else 'EXPERIMENTAL_MATCH' if cover=='PAPER_CRAFT' else 'EXPERIMENTAL_ISSUE'}
        metrics[name]=evaluate(rows,control,cases);comparisons[name]=rows
    chars=character_comparison(output,manifest['images'])
    original=read_json(ROOT/'EVIDENCE/master_final_20261204/naran_real_book_review_checkpoint.json')
    calibration=[{'record_id':'prior-'+key,'independence_group':'NARAN_SAME_BOOK_SUBJECT','split':'CALIBRATION',
        'human_source_text':text,'label':'BROAD_APPEARANCE_CONSISTENT','region_specific_label':UNKNOWN}
        for key,text in original['visual_findings'].items() if 'broadly consistent' in text]
    save(destination/'character-comparison.json',{'rows':chars,'historical_human_annotations':calibration,
        'partition':calibration_partition(calibration),'holdout':[],'identity':UNKNOWN,
        'calibration_status':'INSUFFICIENT; no region-specific negatives or independent holdout. No threshold fitted.'})
    save(destination/'character-review-queue.json',{'status':'AWAITING_REGION_SPECIFIC_HUMAN_LABELS','identity':UNKNOWN,
        'reference_hashes':{k:manifest['images'][k]['sha256'] for k in ('master','angle')},
        'items':[{'image':row['image'],'image_sha256':manifest['images'][row['image']]['sha256'],
            'region':part,'box':box,'human_label':UNKNOWN,'status':'PENDING',
            'independence_group':'NARAN_SAME_BOOK_SUBJECT','split':'CALIBRATION',
            'allowed_labels':['CONSISTENT','INCONSISTENT',UNKNOWN],'model_score_hidden_in_annotation_view':True}
            for row in chars if row['image'] not in ('master','angle') for part,box in row['regions'].items()],
        'holdout':[],'threshold_fitted':False,'generation_authorized':False})
    queue=review_queue(read_json(BASE/'unscored-alerts.json'),baseline['input_manifest_sha256'])
    save(destination/'human-review-queue.json',queue)
    drafts=repair_drafts(comparisons['multi_model'],contract,baseline['input_manifest_sha256'],canonical_sha(compiled))
    save(destination/'repair-drafts.json',{'status':'DRAFT_ONLY','generation_authorized':False,'drafts':drafts})
    report={'status':'COMPLETE_EXPERIMENT','production':'NOT_READY','baseline_reused_not_rerun':True,
        'source_parent':'bccd842d5409ed18aab1d9bc9cb2405a6029c3b0','input_manifest_sha256':baseline['input_manifest_sha256'],
        'stages':stages,'metrics':metrics,'material_comparison':material_rows,'variant_values':variants,
        'comparisons':comparisons,'human_review_queue_count':len(queue['items']),'identity':UNKNOWN,
        'independent_calibration':'NOT_RUN; no independent labeled group','holdout':'EMPTY; NOT_RUN',
        'general_protocol_limit':'Typed jobs for arbitrary validated contracts; free-text action/state entailment remains UNKNOWN. Naran-specific scoring adapter retained for comparable W04 metrics.',
        'model_coverage':'Material uses Moon+Florence; tape uses crop Moon only; remaining metrics reuse W04 single-model observations. DINO supplies uncalibrated character embeddings only.',
        'new_image_generations':0,'paid_api_calls':0,'image_attempts':20,'image_attempt_limit':20,
        'acceptance':{'more_known_errors_detected_than_baseline':metrics['multi_model']['counts']['true_positive_issues']>baseline['evaluation']['counts']['true_positive_issues'],
            'independent_calibration_complete':False,'independent_holdout_complete':False,
            'status':'NOT_MET; improved detection not established'},
        'source_sha256':{n:hashlib.sha256((ROOT/n).read_bytes()).hexdigest() for n in
            ('scene_quality_protocol.py','local_quality_models.py','run_multimodel_quality.py')}}
    for key in manifest['images']:
        with load(key):pass
    report['input_pixels_unchanged']=True
    save(destination/'checkpoint.json',report)
    print(json.dumps({'status':report['status'],'metrics':{k:v['counts'] for k,v in metrics.items()},'production':'NOT_READY'}),flush=True)
    return 0


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('stage',choices=['moon','florence','dino','report'])
    p.add_argument('--images',type=Path,default=Path('.venv/w04-real-assets'))
    p.add_argument('--moon-model',type=Path,default=Path('.venv/w04-model/797e1e4728e49ce676920e72e42cd0cb3948f504'))
    p.add_argument('--florence-model',type=Path,default=Path('.venv/w05-models/Florence-2-base'))
    p.add_argument('--dino-model',type=Path,default=Path('.venv/w05-models/dinov2-small'))
    p.add_argument('--cache',type=Path,default=Path('.venv/w05-hf'))
    p.add_argument('--protocol',type=Path,default=ROOT/'samples/w05_naran_benchmark.json')
    p.add_argument('--report-id',choices=['final','comparison-v2','frozen-final'],default='frozen-final')
    p.add_argument('--output',type=Path,required=True);args=p.parse_args()
    raise SystemExit(make_report(args) if args.stage=='report' else run_stage(args))
