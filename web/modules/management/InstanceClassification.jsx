'use client';
import {useId} from 'react';

const ordered = values => [...values].sort((a,b) => a.localeCompare(b,'es',{sensitivity:'base'}));

export default function InstanceClassification({categories, value, onChange}) {
  const id = useId();
  const category = value.category || '';
  const selected = value.subcategories || [];
  const options = categories[category] || [];
  return <>
    <label>Categoría<select value={category} onChange={event => onChange({category:event.target.value,subcategories:[]})}>
      <option value="">Sin clasificación</option>
      {ordered(Object.keys(categories)).map(item => <option key={item}>{item}</option>)}
      {category && !Object.hasOwn(categories,category) && <option value={category} disabled>{category} (fuera del catálogo)</option>}
    </select></label>
    <div className="instance-subcategories"><span id={id}>Subcategorías</span>
      {category && options.length ? <details><summary aria-labelledby={id}>{selected.length ? selected.join(', ') : 'Seleccionar subcategorías'}</summary>
        <div className="instance-subcategory-options">{ordered(options).map(item => <label key={item}><input type="checkbox" checked={selected.includes(item)} onChange={() => onChange({category,subcategories:selected.includes(item) ? selected.filter(value => value!==item) : [...selected,item]})}/><span>{item}</span></label>)}</div>
      </details> : <span className="instance-subcategory-empty">{category ? 'Sin subcategorías configuradas' : 'Selecciona una categoría'}</span>}
    </div>
  </>;
}
