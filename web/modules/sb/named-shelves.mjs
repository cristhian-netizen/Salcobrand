import {distributions} from '../management/shelf-distributions.mjs';

export const OTHER_NAME='__otra__';
export const UNCLASSIFIED='__sin_clasificacion__';
export const EMPTY_CHOICE={name:'',category:'',subcategory:'',group:''};
export const nameKey=value=>String(value || '').normalize('NFD').replace(/[\u0300-\u036f]/g,'').toLocaleLowerCase('es').trim().replace(/\s+/g,' ');
const unique=values=>[...new Set(values)].sort((a,b)=>a.localeCompare(b,'es',{sensitivity:'base',numeric:true}));

export function namedGroups(points) {
  const byId=new Map(points.map(point=>[point.id,point]));
  return distributions(points.filter(point=>point.infrastructure?.label?.trim()).map(point=>({...point.infrastructure,id:point.id,active:1})))
    .map(row=>({...row,name_key:nameKey(row.label),points:row.members.map(id=>byId.get(id))}));
}

export function resolveNamed(groups,choice) {
  const names=[...new Map(groups.map(group=>[group.name_key,group.label])).entries()].map(([key,label])=>({key,label})).sort((a,b)=>a.label.localeCompare(b.label,'es',{sensitivity:'base',numeric:true}));
  const matches=groups.filter(group=>group.name_key===choice.name);
  const categories=unique(matches.map(group=>group.classification.category || UNCLASSIFIED));
  const category=categories.includes(choice.category) ? choice.category : categories.length===1 ? categories[0] : '';
  const categorized=categories.length>1 && !category ? [] : matches.filter(group=>(group.classification.category || UNCLASSIFIED)===category);
  const subcategories=unique(categorized.flatMap(group=>group.classification.subcategories || []));
  const subcategory=subcategories.includes(choice.subcategory) ? choice.subcategory : subcategories.length===1 ? subcategories[0] : '';
  const filtered=categorized.length>1 && subcategories.length>1 && !subcategory ? [] : categorized.filter(group=>!subcategory || group.classification.subcategories?.includes(subcategory));
  const group=matches.length===1 ? matches[0] : filtered.length===1 ? filtered[0] : filtered.find(group=>group.key===choice.group) || null;
  return {names,matches,categories,category,subcategories,subcategory,filtered,group};
}

export function chooseName(groups,name) {
  const value={...EMPTY_CHOICE,name};
  const resolved=resolveNamed(groups,value);
  return {...value,category:resolved.category,subcategory:resolved.subcategory};
}

export const choiceForGroup=group=>({name:group.name_key,category:group.classification.category || UNCLASSIFIED,subcategory:group.classification.subcategories?.[0] || '',group:group.key});
