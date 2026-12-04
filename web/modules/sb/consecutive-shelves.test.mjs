import {test} from 'node:test';
import assert from 'node:assert/strict';
import {consecutiveRange,locationKey} from './consecutive-shelves.mjs';
const classification={category:'Cuidado',subcategories:['Desodorantes']};
const point=(id,position,location='Pasillo central',extra={})=>({id,infrastructure:{location,location_position:position,width_cm:120,depths:[30,40],product_classification:classification,...extra}});
test('counts only contiguous shelves in the same location and sums widths',()=>{
 const points=[point('a',1),point('b',2),point('c',3),point('display',1,'Junto a cajas')];
 const range=consecutiveRange(points,points[0],3,classification);
 assert.equal(range.maximum,3);assert.equal(range.widthCm,360);assert.deepEqual(range.members.map(p=>p.id),['a','b','c']);
 assert.equal(consecutiveRange(points,points[1],2,classification).widthCm,240);
 assert.equal(consecutiveRange(points,points[3],2,classification).maximum,1);
});
test('gaps, wrong subcategories and depths end the available run',()=>{
 const a=point('a',1),b=point('b',2),c=point('c',3);
 assert.equal(consecutiveRange([a,c],a,2,classification).maximum,1);
 assert(consecutiveRange([a,c],a,2,classification).error);
 assert.equal(consecutiveRange([a,{...b,infrastructure:{...b.infrastructure,depths:[10]}}],a,2,classification).maximum,1);
 assert.equal(consecutiveRange([a,point('b',2,'Pasillo central',{product_classification:{category:'Otra',subcategories:['Otra']}})],a,2,classification).maximum,1);
 assert.equal(consecutiveRange([a,b],a,1,{category:'Cuidado',subcategories:['Higiene']}).maximum,1);
});
test('legacy shelves remain available individually and width never exceeds 30m',()=>{
 const a=point('a',null,'');assert.equal(consecutiveRange([a],a,1,classification).error,'');
 assert.equal(consecutiveRange([],null,1,classification).members.length,0);
 const points=Array.from({length:30},(_,i)=>point(String(i),i+1));
 assert.equal(consecutiveRange(points,points[0],25,classification).maximum,25);
 assert(consecutiveRange(points,points[0],26,classification).error);
 assert.equal(locationKey('Región Pasíllo 1'),locationKey('REGION PASILLO 1'));
 assert.notEqual(locationKey('Región Pasillo 1'),locationKey('Pasillo 1'));
});
