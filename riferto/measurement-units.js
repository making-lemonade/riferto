// Shared normalization policy for saved measurements, legacy markup and trends.
function unitSpec(unit){
  const raw=String(unit||'').trim(),u=raw.replace(/µ/g,'u').replace(/μ/g,'u').replace(/\s+/g,'').replace(/¹²/g,'^12').replace(/⁹/g,'^9').replace(/⁶/g,'^6').replace(/³/g,'^3');
  const map={
    'g/L':['massConc',1,'g/L'],'g/dL':['massConc',10,'g/dL'],'mg/L':['massConc',.001,'mg/L'],'mg/dL':['massConc',.01,'mg/dL'],'ug/L':['massConc',1e-6,'ug/L'],'ng/mL':['massConc',1e-6,'ng/mL'],
    '10^9/L':['cell',1e9,'10*9/L'],'10^12/L':['cell',1e12,'10*12/L'],'10^3/uL':['cell',1e9,'10*3/uL'],'10^6/uL':['cell',1e12,'10*6/uL'],
    '%':['percent',1,'%'],'pg':['pg',1,'pg'],'fL':['fL',1,'fL'],'mmol/L':['mmol',1,'mmol/L'],'umol/L':['umol',1,'umol/L'],'mEq/L':['meq',1,'meq/L'],'IU/L':['iu',1,'[IU]/L'],'mIU/L':['miu',1,'m[IU]/L'],'uIU/mL':['uiuml',1,'u[IU]/mL'],'ng/dL':['ngdl',1,'ng/dL'],'pg/mL':['pgml',1,'pg/mL'],'mg/g':['mgg',1,'mg/g']
  };
  return Object.hasOwn(map,u)?map[u]:[null,1,raw];
}

const NUMBER='[-+]?(?:\\d+(?:[.,]\\d+)?|[.,]\\d+)(?:[eE][-+]?\\d+)?';
const valuePattern=new RegExp('^'+NUMBER+'$');
const rangePattern=new RegExp('^\\s*('+NUMBER+')\\s*[–—-]\\s*('+NUMBER+')\\s*$');
const parseNumber=value=>{
  const raw=String(value??'').trim();
  return valuePattern.test(raw)?Number(raw.replace(',','.')):null;
};

export function canonicalize(value,unit,targetUnit,range){
  const rawUnit=String(unit??'').trim(),chosen=String(targetUnit??'').trim();
  const source=unitSpec(rawUnit),target=unitSpec(chosen);
  // If a conversion isn't defined, carry through the value, interval and source unit together.
  const supported=source[0]!==null&&source[0]===target[0];
  const ratio=supported?source[1]/target[1]:1;
  const convert=value=>Number.isFinite(value)&&Number.isFinite(value*ratio)?value*ratio:null;
  const limits=String(range??'').match(rangePattern);
  return {
    unitUcum:source[2],
    canonicalUnit:supported?chosen:rawUnit,
    canonicalValue:convert(parseNumber(value)),
    canonicalRangeMin:limits?convert(parseNumber(limits[1])):null,
    canonicalRangeMax:limits?convert(parseNumber(limits[2])):null
  };
}

export function readMeasurementSource(item){
  const codeText=item.querySelector('.measurement-code')?.textContent||'';
  const code=codeText.match(/LOINC\s+([^·\s]+)/i)?.[1]||'';
  const label=item.querySelector('.measurement-value')?.textContent?.trim()||'';
  const legacy=label.match(new RegExp('^('+NUMBER+')(?:\\s+(.*))?$'));
  return {
    code:code==='—'?'':code,
    value:item.dataset.sourceValue??legacy?.[1]??'',
    unit:item.dataset.sourceUnit??legacy?.[2]??'',
    range:item.dataset.sourceRange??codeText.split('·').slice(1).join('·').trim()
  };
}
