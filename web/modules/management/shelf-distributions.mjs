const key = value => String(value || '').normalize('NFD').replace(/[\u0300-\u036f]/g,'').toLowerCase().replace(/[^a-z0-9]/g,'');

export function distributions(instances) {
  const rows=[];
  const sorted=instances.filter(i=>i.active).sort((a,b)=>key(a.location).localeCompare(key(b.location)) || (a.location_position ?? Infinity)-(b.location_position ?? Infinity) || a.number-b.number);
  for (const item of sorted) {
    const classification=item.product_classification || {};
    if (!item.label && !item.location && !classification.category) continue;
    const identity=JSON.stringify([item.type_id,item.label || '',key(item.location),classification.category || '',[...(classification.subcategories || [])].sort()]);
    const previous=rows.at(-1);
    if (item.location && previous?._identity===identity && item.location_position===previous._last+1) {
      previous.members.push(item.id);previous.count++;previous._last=item.location_position;previous.readings_count+=item.readings_count || 0;
    } else {
      rows.push({key:item.id,type_id:item.type_id,label:item.label || '',location:item.location || '',classification,
        count:1,members:[item.id],readings_count:item.readings_count || 0,_identity:identity,_last:item.location_position});
    }
  }
  return rows;
}

export function distributionError(rows, types, quantity) {
  for (const type of types) {
    const total=rows.filter(r=>r.type_id===type.id).reduce((sum,r)=>sum+Number(r.count || 0),0);
    const available=Number(quantity(type));
    if (total>available) return `Se requieren ${total} góndolas ${type.name}, pero el PDV tiene ${available}. Aumenta la cantidad disponible de ese tipo o reduce las góndolas consecutivas de las distribuciones.`;
  }
  for (const row of rows) {
    if (row.count===0) continue;
    const count=Number(row.count);
    if (!Number.isInteger(count) || count<1 || count>10000) return 'Góndolas consecutivas debe ser una cantidad entera entre 1 y 10000.';
    if (!row.label.trim() && !row.location.trim() && !row.classification.category) return 'Indica un nombre, una ubicación o una clasificación para la distribución.';
    if (count>1 && !row.location.trim()) return 'Indica una ubicación para distribuir varias góndolas consecutivas.';
  }
  return '';
}

export const distributionPayload = rows => rows.map(row=>({type_id:row.type_id,count:Number(row.count),members:row.members,
  label:row.label,location:row.location,category:row.classification.category || '',subcategories:row.classification.subcategories || []}));
