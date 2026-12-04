export const locationKey = value => String(value || '').normalize('NFD').replace(/[\u0300-\u036f]/g,'').toLowerCase().replace(/[^a-z0-9]/g,'');

export function consecutiveRange(points, anchor, count, classification) {
  if (!anchor) return {members:[],maximum:1,widthCm:0,error:''};
  const members=[anchor], first=anchor.infrastructure;
  const subs=classification.subcategories || [];
  const compatible=point => {
    const item=point.infrastructure, value=item?.product_classification || {};
    return item?.location && locationKey(item.location)===locationKey(first.location)
      && value.category===classification.category && subs.length>0 && subs.every(sub => value.subcategories?.includes(sub))
      && JSON.stringify(item.depths)===JSON.stringify(first.depths);
  };
  if (first?.location && compatible(anchor)) {
    for (let offset=1;offset<30;offset++) {
      const next=points.find(point => point.infrastructure?.location_position===first.location_position+offset && compatible(point));
      if (!next || members.reduce((sum,p)=>sum+p.infrastructure.width_cm,0)+next.infrastructure.width_cm>3000) break;
      members.push(next);
    }
  }
  return {members:members.slice(0,count),maximum:members.length,widthCm:members.slice(0,count).reduce((sum,p)=>sum+p.infrastructure.width_cm,0),
    error:!Number.isInteger(count)||count<1||count>members.length ? 'El tramo ya no está disponible. Revisa ubicación, posición, clasificación y medidas de las góndolas.' : ''};
}
