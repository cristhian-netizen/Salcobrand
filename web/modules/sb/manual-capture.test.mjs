import test from 'node:test';
import assert from 'node:assert/strict';
import {manualValues} from './manual-capture.mjs';
test('manual width is per shelf; blank width is optional',()=>{
  assert.equal(manualValues('1.2','3','Exhibición',['30','40']).total,3.6);
  const blank=manualValues('','2','Isla',['30']);assert.equal(blank.ready,true);assert.equal(blank.total,null);
});
test('quantity, description, depths and total width are validated',()=>{
  for(const count of ['0','31','1.5','abc'])assert.equal(manualValues('1',count,'Isla',['30']).ready,false);
  for(const width of ['0','-1','Infinity','abc','16'])assert.equal(manualValues(width,'2','Isla',['30']).ready,false);
  assert.equal(manualValues('1','2','  ',['30']).ready,false);
  assert.equal(manualValues('1','2','Isla',['']).ready,false);
  assert.equal(manualValues('1','2','Isla',['1001']).ready,false);
});
