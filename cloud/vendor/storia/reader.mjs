// MIT ShevonRuzen, flipbook_reader.py. Scope controls to one reader.
export const readerScript=String.raw`
function mountReader(root,pages){
 const controls=el(root,'nav');
 const previous=button(controls,'Өмнөх',prevPage);
 const badge=el(controls,'span');
 badge.setAttribute('aria-live','polite');
 const next=button(controls,'Дараах',nextPage);
 root.tabIndex=0;
 const sheets=pages.map(page=>el(root,'article',page.text));
let currentPageIndex = 0;
function renderPage(index) {
    if (index < 0 || index >= pages.length) return;
    currentPageIndex = index;
    const page = pages[index];
    badge.textContent='Хуудас '+page.number+' / '+pages.length;
    previous.disabled = currentPageIndex === 0;
    next.disabled = currentPageIndex === pages.length-1;
    sheets.forEach((sheet,i)=>sheet.hidden=i!==index);
}
function prevPage() {
    if (currentPageIndex > 0) {
        renderPage(currentPageIndex - 1);
    }
}

function nextPage() {
    if (currentPageIndex < pages.length - 1) {
        renderPage(currentPageIndex + 1);
    }
}
 root.addEventListener('keydown',e=>{
  if(e.key==='ArrowLeft')prevPage();
  if(e.key==='ArrowRight')nextPage();
 });
 renderPage(0);
}
`;
