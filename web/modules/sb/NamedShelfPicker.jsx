'use client';
import {chooseName,UNCLASSIFIED,OTHER_NAME} from './named-shelves.mjs';

export default function NamedShelfPicker({groups,value,resolution,onChange,disabled=false}) {
  const {names,matches,categories,category,subcategories,subcategory,filtered,group}=resolution;
  return <>
    <label className="full">Nombre de góndola en este PDV<select value={value.name} disabled={disabled} onChange={event=>onChange(chooseName(groups,event.target.value))}>
      <option value="">{names.length ? 'Selecciona una góndola del PDV' : 'Sin góndolas con nombre configuradas'}</option>
      {names.map(name=><option key={name.key} value={name.key}>{name.label}</option>)}
      <option value={OTHER_NAME}>Otra</option>
    </select></label>
    {!names.length && <p className="sb-hint full">El administrador puede configurar los nombres y sus datos asociados en Puntos de venta.</p>}
    {matches.length>1 && <>
      <p className="sb-hint full">Hay más de una distribución con este nombre. Selecciona su categoría y subcategoría para identificarla.</p>
      <label>Categoría para diferenciar<select value={category} disabled={disabled || categories.length===1} onChange={event=>onChange({...value,category:event.target.value,subcategory:'',group:''})}><option value="">Selecciona una categoría</option>{categories.map(item=><option key={item} value={item}>{item===UNCLASSIFIED ? 'Sin clasificación' : item}</option>)}</select></label>
      <label>Subcategoría para diferenciar<select value={subcategory} disabled={disabled || subcategories.length<2} onChange={event=>onChange({...value,category,subcategory:event.target.value,group:''})}><option value="">{subcategories.length ? 'Selecciona una subcategoría' : 'Sin subcategorías configuradas'}</option>{subcategories.map(item=><option key={item}>{item}</option>)}</select></label>
      {filtered.length>1 && <label className="full">Distribución de la góndola<select value={group?.key || ''} disabled={disabled} onChange={event=>onChange({...value,category,subcategory,group:event.target.value})}><option value="">Selecciona la ubicación o el tipo correspondiente</option>{filtered.map(item=><option key={item.key} value={item.key}>{item.location || 'Sin ubicación'} · {item.points[0].infrastructure.type_name} · {item.count} góndola(s){item.points[0].infrastructure.location_position ? ` · Desde posición ${item.points[0].infrastructure.location_position}` : ''}</option>)}</select></label>}
    </>}
  </>;
}
