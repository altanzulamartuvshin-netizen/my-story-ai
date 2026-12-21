// Native 3D rasterizer for the fixed sunroom camera. Geometry from Blender only.
// g++ -std=c++17 -O3 sunroom_raster.cpp -o sunroom_raster
#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <stdexcept>
#include <string>
#include <vector>
using namespace std;
struct V {
    float x,y,z;
    V operator+(V b) const{return {x+b.x,y+b.y,z+b.z};}
    V operator-(V b) const{return {x-b.x,y-b.y,z-b.z};}
    V operator*(float f) const{return {x*f,y*f,z*f};}
    V mul(V b) const{return {x*b.x,y*b.y,z*b.z};}
    float dot(V b) const{return x*b.x+y*b.y+z*b.z;}
    V unit() const{return *this*(1.f/sqrtf(max(1.e-12f,dot(*this))));}
};
struct Mat {
    float a[4][4];
    float row(int k,V p,float w=1) const{
        return p.x*a[k][0]+p.y*a[k][1]+p.z*a[k][2]+a[k][3]*w;
    }
    V apply(V p,float w=1) const{return {row(0,p,w),row(1,p,w),row(2,p,w)};}
};
struct Vert { V pos,n,color; };
struct Tri {int i,j,k;};
struct Group {
    int root,kind;
    vector<Vert> mesh;
    vector<Tri> tris;
    vector<V> morph;
    vector<V> shade;
};
struct Frame {vector<Mat> roots;vector<float> weights;};
Mat camera;
V eye;
vector<Group> groups;
array<Frame,120> frames;
int poses;
constexpr int W=1920,H=1080,X=360,Y=0,RW=1456,RH=792;
using Byte=unsigned char;
vector<Byte> baked(W*H*3),plate(W*H*3),output(W*H*3);
template<class T>void load(FILE* f,T* data,size_t n=1){
    if(!f||fread(data,sizeof(T),n,f)!=n)throw runtime_error("short input");
}
void geometry(){
    FILE*f=fopen("geometry.bin","rb");
    int ng,nr;
    load(f,&ng);load(f,&nr);load(f,&poses);
    if(ng<1||ng>150||nr!=12||poses!=10)throw runtime_error("bad rig header");
    load(f,&camera);load(f,&eye);
    groups.resize(ng);
    for(auto&g:groups){
        int nv,nt;
        load(f,&g.root);load(f,&g.kind);load(f,&nv);load(f,&nt);
        if(nv<=0||nv>4000000||nt<1||nt>9000000||g.root<0||g.root>=nr||g.kind<0||g.kind>5)throw runtime_error("bad group");
        g.mesh.resize(nv);g.tris.resize(nt);g.shade.resize(nv);
        if(g.kind!=5)load(f,g.mesh.data(),nv);
        else{
            if(g.root>1)throw runtime_error("missing jaw");
            g.morph.resize(nv*poses);
            for(int i=0;i<nv;i++){load(f,&g.mesh[i]);load(f,&g.morph[i*poses],poses);}
        }
        load(f,g.tris.data(),nt);
        for(auto t:g.tris)if(min({t.i,t.j,t.k})<0||max({t.i,t.j,t.k})>=nv)throw runtime_error("bad index");
    }
    for(auto&fr:frames){
        fr.roots.resize(nr);fr.weights.resize(poses*2);
        load(f,fr.roots.data(),nr);load(f,fr.weights.data(),poses*2);
    }
    if(fgetc(f)!=EOF)throw runtime_error("extra data");
    fclose(f);
    FILE *occ=fopen("occlusion.bin","rb");
    int nv,nt; load(occ,&nv);load(occ,&nt);
    if(nv<1||nv>2000000||nt<1||nt>4000000)throw runtime_error("occluder size");
    Group o;o.kind=6;o.root=-1;o.mesh.resize(nv);o.tris.resize(nt);
    for(auto&v:o.mesh)load(occ,&v.pos);
    load(occ,o.tris.data(),nt);
    for(auto t:o.tris)if(min({t.i,t.j,t.k})<0||max({t.i,t.j,t.k})>=nv)throw runtime_error("occluder index");
    fclose(occ);groups.push_back(move(o));
}
V position(const Group&g,int i,const Frame&f){
    V p=g.mesh[i].pos;
    if(g.kind==6)return p;
    if(g.kind==5){
        p={0,0,0};
        for(int j=0;j<poses;j++)p=p+g.morph[i*poses+j]*f.weights[g.root*poses+j];
    }
    return f.roots[g.root].apply(p);
}
V project(V p){
    float z=camera.row(3,p);
    return {(1+camera.row(0,p)/z)*(.5f*W)-X,(1-camera.row(1,p)/z)*(.5f*H)-Y,z};
}
float sat(float x){return max(0.f,min(x,1.f));}
V mix(V a,V b,float s){return a*(1-s)+b*s;}
V illumination(V color,V n,V view,int kind){
    float l=sat(n.dot({-.72f,-.46f,.52f})), fill=sat(n.dot({.63f,-.77f,.1f}));
    float edge=1-sat(fabs(n.dot(view))), rim=edge*edge*sat(n.dot({-.76f,.44f,.41f}));
    V energy={.56f+.56f*l+.36f*fill,.46f+.58f*l+.32f*fill,.44f+.51f*l+.33f*fill};
    float shine=kind==1?.08f*powf(sat(n.dot({-.42f,-.7f,.57f})),16.f):0;
    if(kind==2||kind==5)energy={.92f,.8f,.75f};
    V rgb=color.mul(energy)+V{1,.65f,.38f}*(rim*(kind==1?.16f:.28f)+shine);
    return {sqrtf(sat(rgb.x)),sqrtf(sat(rgb.y)),sqrtf(sat(rgb.z))};
}
struct Hit { float z=999;int group=-1; };
vector<Hit> referenceDepth(RW*RH);
vector<Hit> depth;
vector<V> rgb,screen,colors;
void render(int index,int ss,bool bake){
    const Frame&f=frames[index];
    int w=ss*RW,h=ss*RH;
    depth.assign(w*h,Hit{});
    rgb.resize(w*h);
    for(int gi=0;gi<(int)groups.size();gi++){
        Group&g=groups[gi];
        screen.resize(g.mesh.size());
        colors.resize(g.mesh.size());
        for(int i=0;i<(int)g.mesh.size();i++){
            V pos=position(g,i,f);
            V q=project(pos);
            screen[i]={q.x*ss-.5f,q.y*ss-.5f,q.z};
            if(!bake&&g.kind!=6){
                V n=f.roots[g.root].apply(g.mesh[i].n,0).unit();
                V analytic=illumination(g.mesh[i].color,n,(eye-pos).unit(),g.kind);
                colors[i]=analytic+g.shade[i];
            }
        }
        for(Tri t:g.tris){
            V p=screen[t.i],a=screen[t.j],b=screen[t.k];
            int x0=max(0,(int)ceilf(min({p.x,a.x,b.x}))),x1=min(w-1,(int)floorf(max({p.x,a.x,b.x})));
            if(x0>x1)continue;
            int y0=max(0,(int)ceilf(min({p.y,a.y,b.y}))),y1=min(h-1,(int)floorf(max({p.y,a.y,b.y})));
            if(y0>y1)continue;
            a=a-p;b=b-p;
            float det=a.x*b.y-a.y*b.x;
            if(fabs(det)<1e-7f)continue;
            float inv=1.f/det;
            for(int y=y0;y<=y1;y++)for(int x=x0;x<=x1;x++){
                float u=((x-p.x)*b.y-(y-p.y)*b.x)*inv;
                float v=((y-p.y)*a.x-(x-p.x)*a.y)*inv;
                if(u<-.00001f||v<-.00001f||u+v>1.00001f)continue;
                float z=p.z+u*a.z+v*b.z;
                int k=y*w+x;
                if(z>=depth[k].z)continue;
                depth[k]={z,g.kind==6?-1:gi};
                if(!bake&&g.kind!=6)rgb[k]=colors[t.i]*(1-u-v)+colors[t.j]*u+colors[t.k]*v;
            }
        }
    }
    if(bake){referenceDepth=depth;return;}
    output=plate;
    for(int y=0;y<RH;y++)for(int x=0;x<RW;x++){
        int k=3*((Y+y)*W+X+x);
        V sum={};int coverage=0;
        for(int a=0;a<ss;a++)for(int b=0;b<ss;b++){
            int j=(y*ss+a)*w+x*ss+b;
            if(depth[j].group<0)continue;
            sum=sum+rgb[j];coverage++;
        }
        if(!coverage)continue;
        V bg={float(plate[k]),float(plate[k+1]),float(plate[k+2])};
        V color=(sum*255+bg*(ss*ss-coverage))*(1.f/(ss*ss));
        output[k]=clamp(color.x+.5f,0.f,255.f);
        output[k+1]=clamp(color.y+.5f,0.f,255.f);
        output[k+2]=clamp(color.z+.5f,0.f,255.f);
    }
}
// Store indirect illumination at visible mesh vertices; hidden surfaces retain
// their material. Use real perspective and a fresh depth buffer for each pose.
bool refMask(int k){return referenceDepth[k].group>=0;}
void bakeLighting(){
    const Frame&f=frames[46];
    render(46,1,true);
    // Only use the empty room pass at surfaces that may become exposed.
    // Outside the silhouette keep the higher-sample Cycles result, with no crop seam.
    const int stride=RW+1;
    vector<int> integral((RH+1)*stride);
    for(int y=0;y<RH;y++){
        int row=0;
        for(int x=0;x<RW;x++){
            row+=refMask(y*RW+x);
            integral[(y+1)*stride+x+1]=row+integral[y*stride+x+1];
        }
    }
    for(int y=0;y<RH;y++)for(int x=0;x<RW;x++){
        int l=max(x-13,0),r=min(x+14,RW),a=max(y-13,0),b=min(y+14,RH);
        int count=integral[b*stride+r]-integral[a*stride+r]-integral[b*stride+l]+integral[a*stride+l];
        int k=3*((y+Y)*W+x+X);
        float useRoom=refMask(y*RW+x)?1.f:sat(count/130.f);
        for(int j=0;j<3;j++)plate[k+j]=roundf(useRoom*plate[k+j]+(1-useRoom)*baked[k+j]);
    }

    for(int gi=0;gi<(int)groups.size();gi++){
        Group&g=groups[gi];
        if(g.kind==2||g.kind==5||g.kind==6)continue;
        vector<Byte> visible(g.mesh.size());
        for(int i=0;i<(int)g.mesh.size();i++){
            V p=position(g,i,f),q=project(p);
            V n=f.roots[g.root].apply(g.mesh[i].n,0).unit();
            V orig=illumination(g.mesh[i].color,n,(eye-p).unit(),g.kind);
            int x0=int(q.x),y0=int(q.y);
            V sum={};float weight=0;
            for(int y=y0-1;y<=y0+1;y++)for(int x=x0-1;x<=x0+1;x++){
                if(x<0||x>=RW||y<0||y>=RH)continue;
                auto h=referenceDepth[y*RW+x];
                if(h.group!=gi||fabsf(h.z-q.z)>.022f)continue;
                int k=((y+Y)*W+x+X)*3;
                float wt=1.f/(1+2*((x+.5f-q.x)*(x+.5f-q.x)+(y+.5f-q.y)*(y+.5f-q.y)));
                sum=sum+V{float(baked[k]),float(baked[k+1]),float(baked[k+2])}*wt;
                weight+=wt;
            }
            if(weight>.05f){
                V diff=sum*(1.f/(255*weight))-orig;
                if(g.kind==0&&fabsf(diff.x)>.32f)continue;
                if(g.kind==4&&g.root<2&&g.mesh[i].color.x<.1f&&diff.x>.38f&&diff.y<.78f*diff.x)continue;
                if(g.kind==4&&g.root>=4)continue;
                visible[i]=1;
                g.shade[i]=diff*(g.kind==1?.86f:.92f);
            }
        }
        // Interpolate indirect lighting over adjacent surface vertices at grazing angles.
        if(g.kind==0||g.root==2||g.root==3){
            vector<int> counts(g.mesh.size());
            vector<V> acc(g.mesh.size());
            for(int pass=0;pass<10;pass++){
                fill(counts.begin(),counts.end(),0);
                fill(acc.begin(),acc.end(),V{});
                auto add=[&](int a,int b){
                    if(visible[b]){acc[a]=acc[a]+g.shade[b];counts[a]++;}
                };
                for(auto tr:g.tris){
                    add(tr.i,tr.j);add(tr.j,tr.i);add(tr.k,tr.i);
                    add(tr.i,tr.k);add(tr.k,tr.j);add(tr.j,tr.k);
                }
                for(int i=0;i<(int)g.mesh.size();++i)if(counts[i]){
                    V avg=acc[i]*(1.f/counts[i]);
                    g.shade[i]=visible[i]?mix(g.shade[i],avg,.12f):avg;
                    visible[i]=1;
                }
            }
        }
    }
}
int main(int argc,char**argv){
    if(argc!=4)return 1;
    geometry();
    int first=atoi(argv[1]),last=atoi(argv[2]),ss=atoi(argv[3]);
    if(first<1||last>120||first>last||ss<1||ss>3)return 2;
    FILE*a=fopen("light.rgb","rb"),*b=fopen("room.rgb","rb");
    load(a,baked.data(),baked.size());load(b,plate.data(),plate.size());
    fclose(a);fclose(b);
    bakeLighting();
    for(int i=first;i<=last;i++){
        render(i-1,ss,false);
        if(fwrite(output.data(),1,output.size(),stdout)!=output.size())return 3;
        fprintf(stderr,"%d\n",i);
    }
}
