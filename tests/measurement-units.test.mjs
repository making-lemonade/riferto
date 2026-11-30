import test from 'node:test';
import assert from 'node:assert/strict';
import {canonicalize,readMeasurementSource} from '../riferto/measurement-units.js';

test('an unsupported conversion retains the source unit, value and range',()=>{
  assert.deepEqual(canonicalize('7','mmol/L','mg/dL','4,1 – 6,7'),{
    unitUcum:'mmol/L',canonicalUnit:'mmol/L',canonicalValue:7,
    canonicalRangeMin:4.1,canonicalRangeMax:6.7
  });
});

test('supported mass conversion changes both value and range consistently',()=>{
  const c=canonicalize('120','mg/L','mg/dL','100–140');
  assert.equal(c.canonicalUnit,'mg/dL');
  assert.equal(c.canonicalValue,12);
  assert.equal(c.canonicalRangeMin,10);
  assert.equal(c.canonicalRangeMax,14);
});

test('missing or unknown units cannot acquire a target unit',()=>{
  for(const unit of ['','other', 'constructor']){
    const c=canonicalize('0',unit,'mg/dL','-3 – -1');
    assert.equal(c.canonicalUnit,unit);
    assert.equal(c.canonicalValue,0);
    assert.equal(c.canonicalRangeMin,-3);
    assert.equal(c.canonicalRangeMax,-1);
  }
});

test('empty and non-scalar measurements are not plotted as numbers',()=>{
  for(const value of ['','<7','non numerico','1e999']){
    assert.equal(canonicalize(value,'mg/L','mg/dL','').canonicalValue,null);
  }
  assert.equal(canonicalize('1,2e2','mg/L','mg/dL','').canonicalValue,12);
});

test('source attributes win; legacy report markup can be read without derived values',()=>{
  const elements={'.measurement-code':'LOINC 2345-7 · 4–6','.measurement-value':'7 mmol/L'};
  const item={dataset:{canonicalValue:'7',canonicalUnit:'mg/dL'},querySelector:s=>({textContent:elements[s]})};
  assert.deepEqual(readMeasurementSource(item),{code:'2345-7',value:'7',unit:'mmol/L',range:'4–6'});
  item.dataset.sourceUnit='';
  assert.equal(readMeasurementSource(item).unit,'');
});
