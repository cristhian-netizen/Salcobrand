import {test} from 'node:test';
import assert from 'node:assert/strict';
import {namedGroups,resolveNamed,chooseName,nameKey,UNCLASSIFIED} from './named-shelves.mjs';
import {consecutiveRange} from './consecutive-shelves.mjs';
const point=(id,label,position,category='Cuidado',subcategories=['Desodorantes'],location='Pasillo',type='g1')=>({id,infrastructure:{id:'instance-'+id,label,location,location_position:position,type_id:type,type_name:type.toUpperCase(),number:position,width_cm:100,depths:[30,30],product_classification:{category,subcategories}}});
test('a named three-shelf distribution resolves automatically and orders physical members',()=>{
 const groups=namedGroups([point('c','Desodorantes',3),point('a','Desodorantes',1),point('b','Desodorantes',2)]);
 const result=resolveNamed(groups,chooseName(groups,nameKey('Desodorantes')));
 assert.equal(result.names.length,1);assert.equal(result.group.count,3);assert.deepEqual(result.group.members,['a','b','c']);
 assert.equal(result.group.classification.category,'Cuidado');assert.deepEqual(result.group.classification.subcategories,['Desodorantes']);
});
test('duplicate names with different categories require category selection',()=>{
 const groups=namedGroups([point('a','Cremas',1,'Dermo',['Cremas'],'Centro'),point('b','Cremas',1,'Capilar',['Cremas'],'Cajas')]);
 const choice=chooseName(groups,nameKey('Cremas'));assert.equal(resolveNamed(groups,choice).group,null);
 assert.equal(resolveNamed(groups,{...choice,category:'Dermo'}).group.members[0],'a');
 assert.equal(resolveNamed(groups,{...choice,category:'Capilar'}).group.members[0],'b');
});
test('subcategories differentiate the same name and category without reducing stored multi-selection',()=>{
 const groups=namedGroups([point('a','Promoción',1,'Cuidado',['Desodorantes','Higiene'],'Centro'),point('b','Promoción',1,'Cuidado',['Salud sexual'],'Cajas')]);
 const choice=chooseName(groups,nameKey('Promoción'));assert.equal(choice.category,'Cuidado');assert.equal(resolveNamed(groups,choice).group,null);
 const resolved=resolveNamed(groups,{...choice,subcategory:'Desodorantes'});
 assert.deepEqual(resolved.group.classification.subcategories,['Desodorantes','Higiene']);
 assert.equal(resolveNamed(groups,{...choice,subcategory:'Salud sexual'}).group.members[0],'b');
});
test('remaining duplicate classifications require an explicit location/type choice',()=>{
 const groups=namedGroups([point('a','Marca',1,'Dermo',['Cremas'],'Centro','g1'),point('b','Marca',1,'Dermo',['Cremas'],'Cajas','g2')]);
 const choice=chooseName(groups,nameKey('Marca'));let result=resolveNamed(groups,choice);
 assert.equal(result.filtered.length,2);assert.equal(result.group,null);
 result=resolveNamed(groups,{...choice,group:groups.find(g=>g.members.includes('b')).key});assert.equal(result.group.points[0].infrastructure.type_id,'g2');
 assert.equal(resolveNamed(groups,{...choice,group:'foreign-pdv'}).group,null);
});
test('a selected name never includes an adjacent differently named distribution or unnamed inventory',()=>{
 const points=[point('a','Pasillo',1),point('b','Pasillo',2),point('c','Pasillo',3),point('d','Patrocinio',4),point('e','Patrocinio',5),point('free','',6)];
 const groups=namedGroups(points);assert.equal(groups.length,2);
 const group=resolveNamed(groups,chooseName(groups,nameKey('Pasillo'))).group;
 assert.equal(consecutiveRange(group.points,group.points[0],3,group.classification).maximum,3);
 assert.equal(resolveNamed(groups,chooseName(groups,'missing')).group,null);
});

test('a duplicate name with no classification can still be selected explicitly',()=>{
 const groups=namedGroups([point('a','Nombre',1,'',[],'Centro'),point('b','Nombre',1,'Dermo',['Cremas'],'Cajas')]);
 const choice=chooseName(groups,nameKey('Nombre'));assert.equal(resolveNamed(groups,choice).group,null);
 assert.equal(resolveNamed(groups,{...choice,category:UNCLASSIFIED}).group.members[0],'a');
});
