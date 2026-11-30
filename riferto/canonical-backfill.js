import {canonicalize,readMeasurementSource} from './measurement-units.js';

const reportsList=document.querySelector('#reportsList');
let defaults=new Map();

function apply(){
  for(const item of reportsList?.querySelectorAll('.measurement-item')||[]){
    // The report renderer already derives metadata for structured source fields.
    if(item.dataset.sourceValue!==undefined)continue;
    const {code,value,unit,range}=readMeasurementSource(item);
    if(!code)continue;
    const normalized=canonicalize(value,unit,defaults.get(code)||item.dataset.canonicalUnit,range);
    if(normalized.canonicalValue===null)continue;
    item.dataset.canonicalValue=String(normalized.canonicalValue);
    item.dataset.canonicalUnit=normalized.canonicalUnit;
    item.dataset.unitUcum=normalized.unitUcum;
    item.dataset.canonicalMin=normalized.canonicalRangeMin??'';
    item.dataset.canonicalMax=normalized.canonicalRangeMax??'';
  }
}

fetch('./loinc-common.json').then(r=>r.json()).then(items=>{
  defaults=new Map(items.map(x=>[x.code,x.canonicalUnit||x.commonUnits?.[0]||'']));
  apply();
}).catch(()=>{});
if(reportsList)new MutationObserver(()=>requestAnimationFrame(apply)).observe(reportsList,{childList:true,subtree:true});
