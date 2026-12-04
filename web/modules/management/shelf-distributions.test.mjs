import {test} from 'node:test';
import assert from 'node:assert/strict';
import {distributions,distributionError,distributionPayload} from './shelf-distributions.mjs';
const type={id:'g1',name:'G1'};
const row=(count,sub)=>({key:sub,type_id:'g1',label:sub,location:sub,count,members:[],classification:{category:'Cuidado',subcategories:[sub]}});
test('three plus three in two subcategories exceeds the shared four physical shelves',()=>{
 const rows=[row(3,'Desodorantes'),row(3,'Higiene')];
 assert.match(distributionError(rows,[type],()=>4),/Se requieren 6 góndolas G1, pero el PDV tiene 4/);
 assert.equal(distributionError(rows,[type],()=>6),'');
 rows[1].count=1;assert.equal(distributionError(rows,[type],()=>4),'');
});
test('one distribution covering multiple subcategories is counted once',()=>{
 const rows=[{...row(3,'Desodorantes'),classification:{category:'Cuidado',subcategories:['Desodorantes','Higiene']}}];
 assert.equal(distributionError(rows,[type],()=>4),'');
 assert.equal(distributionPayload(rows)[0].count,3);
});
test('the quantity is the number of physical members, never their stored positions',()=>{
 const item=(id,position,label='Desodorantes')=>({id,type_id:'g1',active:1,number:position,label,location:'Pasillo',location_position:position,product_classification:{category:'Cuidado',subcategories:['Desodorantes']}});
 const units=[item('a',3),item('b',4),item('c',5),{id:'free',type_id:'g1',active:1,number:6,label:'',location:'',product_classification:{}}];
 const rows=distributions(units);assert.equal(rows.length,1);assert.equal(rows[0].count,3);assert.deepEqual(rows[0].members,['a','b','c']);
 const split=distributions([item('a',1),item('b',3)]);assert.equal(split.length,2);assert.deepEqual(split.map(r=>r.count),[1,1]);
});
test('separate displays and names remain independent and location is required for a group',()=>{
 const rows=[row(3,'Desodorantes'),{...row(1,'Higiene'),location:''}];
 assert.equal(distributionError(rows,[type],()=>4),'');
 rows[1].count=2;assert.match(distributionError(rows,[type],()=>6),/Indica una ubicación/);
});
