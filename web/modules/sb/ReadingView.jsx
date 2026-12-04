'use client';
import SortableTable from '../tables/SortableTable';

import Img from '../common/Img';
import {useState} from 'react';
import {api, fmt, download} from '../../lib/sb';
import {can} from '../../lib/profiles.mjs';
import {Card, Metric, StatusPill, Pill, Empty} from './ui';
import MeasurementReview from './MeasurementReview';
import ScoreBreakdown from '../measurement-details/ScoreBreakdown';
import {LEGEND as PRECISION_LEGEND, hasPrecisionBoxes, imageSizeFor, overlayFor, precisionSummary} from './precision-map.mjs';

const clp = v => typeof v === 'number' ? '$' + Math.round(v).toLocaleString('es-CL') : '—';
const BOX = {ok: '#12b76a', match: '#12b76a', confirmed: '#12b76a', low: '#f79009', unmatched: '#f79009', unreadable: '#f79009', missing: '#f04438', gap: '#f04438', foreign: '#6172f3'};
// Solo para las lecturas del motor local, que traen las cajas en engine.images (estado frente al planograma).
const PLANOGRAM_LEGEND = 'Verde: correcto · Naranjo: bajo lo esperado o sin identificar · Rojo: falta · Azul: fuera de planograma.';

function Photo({url, index, engineImage, products, precision}) {
  const planogramSize = engineImage?.items?.length > 0 ? engineImage.size : null;
  const rects = !planogramSize && precision ? overlayFor(products, index) : [];
  const engineSize = rects.length ? imageSizeFor(products, index) : null;
  const [naturalSize, setNaturalSize] = useState(null);
  const precisionSize = rects.length ? engineSize || naturalSize : null;
  const size = planogramSize || precisionSize;
  const statusByItem = new Map(products.filter(p => p.image_index === index && p.item_index != null).map(p => [p.item_index, p.planogram_status || p.match_status]));
  return <figure className="sb-photo">
    <Img src={url} alt={`Foto ${index + 1} de la góndola`} style={size ? {aspectRatio: `${size[0]} / ${size[1]}`} : undefined}
      onLoad={rects.length && !engineSize ? img => setNaturalSize([img.naturalWidth, img.naturalHeight]) : undefined}/>
    {planogramSize && <svg viewBox={`0 0 ${size[0]} ${size[1]}`} preserveAspectRatio="none" aria-hidden="true">
      {engineImage.items.map(item => { const [x1, y1, x2, y2] = item.box; const color = BOX[statusByItem.get(item.index) || item.status] || '#98a2b3';
        return <rect key={item.index} x={x1} y={y1} width={x2 - x1} height={y2 - y1} fill="none" stroke={color} strokeWidth={Math.max(3, size[0] / 400)} rx="4"/>; })}
    </svg>}
    {precisionSize && <svg className="sb-pm" viewBox={`0 0 ${precisionSize[0]} ${precisionSize[1]}`} preserveAspectRatio="none" role="img"
      aria-label={`Mapa de precisión de la foto ${index + 1}`}>
      {rects.map(({key, box: [x1, y1, x2, y2], cls, title}) => <g key={key} className={`sb-pm-box ${cls}`}><title>{title}</title>
        <rect className="halo" x={x1} y={y1} width={x2 - x1} height={y2 - y1} rx="4"/>
        <rect className="mark" x={x1} y={y1} width={x2 - x1} height={y2 - y1} rx="4"/></g>)}
    </svg>}
    <figcaption>Foto {index + 1}{engineImage ? ` · ${engineImage.boxes ?? engineImage.items?.length ?? 0} detecciones` : rects.length ? ` · ${rects.length} cajas` : ''}</figcaption>
  </figure>;
}

// Indicador del resultado al lado de la foto: cuánto del mapa es seguro, por confirmar, sin identificar o hueco.
function PrecisionPanel({summary}) {
  const confidence = summary.meanConfidence == null ? null : Math.round(summary.meanConfidence * 100);
  return <aside className="sb-pm-panel" aria-label="Mapa de precisión">
    <h3>Mapa de precisión</h3>
    <p className="sb-pm-total">{summary.total} {summary.total === 1 ? 'posición' : 'posiciones'}: caras de producto y huecos</p>
    <div className="sb-pm-bar" aria-hidden="true">{summary.classes.filter(c => c.count).map(c =>
      <span key={c.cls} className={c.cls} style={{flexGrow: c.count}}/>)}</div>
    <ul>{summary.classes.map(c => <li key={c.cls} className={c.cls}>
      <span className="sb-pm-chip" aria-hidden="true"/><span>{c.label}</span><b>{c.count}</b><span className="sb-pm-pct">{c.pct} %</span></li>)}</ul>
    {confidence !== null && <p className="sb-pm-confidence">Confianza media de lo identificado <b>{confidence} %</b></p>}
  </aside>;
}

export default function ReadingView({reading, user, onDeleted, onConfirmGo, onMoved, showExport = true, onReviewChanged}) {
  const [review, setReview] = useState(reading.review);
  const [tab, setTab] = useState('productos');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [moveError, setMoveError] = useState('');
  // Los productos reconocidos calzan mucho mejor con el planograma de otra góndola del local (gondola_check.py).
  const suggestion = reading.engine?.gondola_check?.suggested_point_id ? reading.engine.gondola_check : null;
  const c = reading.compliance, s = reading.standards || {};
  const reference = reading.planogram_reference;
  const hasPlan = !!reading.planogram_id;
  const missingPositions = reference?.status === 'missing_positions';
  const planHint = c ? `${c.total_filled_facings} de ${c.total_expected_facings} caras esperadas${c.placement_pct != null ? ` · ubicación correcta ${fmt.pct(c.placement_pct)}` : ''}`
    : hasPlan ? `${reference?.name || 'Planograma asociado'} · ${missingPositions ? 'Sin posiciones configuradas' : 'Comparación no disponible'}` : 'Sin planograma asociado';
  const planMessage = hasPlan
    ? missingPositions ? 'El planograma está asociado a esta medición, pero no tiene posiciones de productos ni caras esperadas configuradas. Para calcular cumplimiento y reposición, el Administrador debe completar los productos, niveles, posiciones y caras en el módulo Planogramas.'
      : 'Esta medición tiene un planograma asociado, pero no hay una comparación disponible con su referencia de captura.'
    : reading.infrastructure?.captureMode==='consecutive' ? 'Este tramo se analizó sin un planograma compatible seleccionado. Para comparar nuevas capturas, el Administrador debe asignar una referencia que cubra esta cantidad de góndolas y el usuario debe elegirla al escanear.' : 'Esta medición no tiene un planograma asociado. Las referencias para nuevas capturas se asignan desde el módulo Planogramas.';
  const products = reading.products || [];
  const images = reading.engine?.images || [];
  // Lecturas del motor local: cajas por estado de planograma. Las demás (Kilby): mapa de precisión con las cajas de cada
  // producto cuando las traen, y el indicador del resultado al lado de la foto (también sin cajas, en lecturas antiguas).
  const planogramOverlay = images.some(image => image?.items?.length > 0 && image?.size);
  const precisionOverlay = !planogramOverlay && hasPrecisionBoxes(products);
  const precision = planogramOverlay ? null : precisionSummary(products);
  const photoLegend = planogramOverlay ? PLANOGRAM_LEGEND : precisionOverlay ? `${PRECISION_LEGEND}.` : undefined;
  // Filas que el motor leyó como nivel pero quedan fuera del planograma (cartel sobre la góndola, base vacía).
  const alignment = reading.engine?.level_alignment;
  const droppedRows = alignment?.applied ? (alignment.dropped_levels || []).length : 0;
  const droppedHint = droppedRows ? ` · ${droppedRows} fila${droppedRows === 1 ? '' : 's'} fuera del planograma descartada${droppedRows === 1 ? '' : 's'}` : '';
  async function remove() {
    if (!window.confirm(`¿Eliminar la lectura #${reading.id}? Las fotos se conservan.`)) return;
    setBusy(true); setError('');
    try { await api(`/api/readings/${reading.id}`, {method: 'DELETE'}); onDeleted?.(); } catch (e) { setError(e.message); } finally { setBusy(false); }
  }
  async function move() {
    setBusy(true); setMoveError('');
    try { onMoved?.(await api(`/api/readings/${reading.id}/move`, {method: 'POST', body: {point_id: suggestion.suggested_point_id}})); }
    catch (e) { setMoveError(e.message); } finally { setBusy(false); }
  }
  return <>
    {suggestion && <div className="sb-warning" role="status">
      <p>Esta foto parece de <b>{suggestion.suggested_name}</b>: {suggestion.suggested_matches} productos de su planograma, contra {suggestion.current_matches} del de esta góndola.</p>
      {can(user, 'scan') && <button type="button" disabled={busy} onClick={move}>Mover la medición a {suggestion.suggested_name}</button>}
      {moveError && <p className="sb-warning-error" role="alert">{moveError}</p>}
    </div>}
    <div className="sb-metrics reading-summary" aria-label="Métricas de la medición">
      <article className="sb-metric"><span>Puntaje de exhibición</span>
        <div className="sb-score" style={{marginTop: 8}}><div className="ring" style={{'--p': s.overall_score ?? 0, '--c': s.grade_color || 'var(--nv-primary)'}}><span>{s.overall_score ?? '—'}</span></div>
          <div className="reading-score-text"><strong style={{fontSize: 20, margin: 0}}>{s.grade || 'Sin dato'}</strong>
            <dl className="reading-score-components">{[['Stock',s.stock_score],['Espacio',s.space_score],['Precios',s.price_score],['Orden',s.organization_score]].map(([label,value]) => <div key={label}><dt>{label}</dt><dd>{value ?? 'Sin evaluar'}</dd></div>)}</dl>
          </div></div>
      </article>
      <Metric label="Cumplimiento de planograma" value={c ? fmt.pct(c.compliance_pct) : '—'} hint={planHint}/>
      <Metric label="Caras detectadas" value={fmt.num(reading.total_facings)} hint={`${reading.shelf_levels_detected ?? '—'} niveles · espacio vacío ${fmt.pct(reading.empty_space_pct)}${droppedHint}`}/>
      <Metric label="Detecciones inciertas" value={fmt.num(reading.needs_review)} hint={c ? `Impacto estimado ${clp(c.impact_clp)}` : 'Recortes dudosos del motor'}/>
    </div>
    {reading.level_validation && <div className="sb-warning shelf-level-warning" role="alert"><strong>Verifica los niveles de la góndola</strong><p>{reading.level_validation.status==='mismatch'
      ? `${reading.level_validation.shelf_name}: se configuraron ${reading.level_validation.expected} niveles, pero el motor detectó ${reading.level_validation.detected}. Revisa que la foto y la góndola seleccionada correspondan.`
      : `${reading.level_validation.shelf_name}: no se pudo verificar el número de niveles. Se esperaban ${reading.level_validation.expected}.`}</p><p className="sb-hint">La detección es anterior al ajuste al planograma. No se ha cambiado el tipo ni las medidas de la góndola.</p></div>}
    {reading.infrastructure?.captureMode==='consecutive' && <Card title="Tramo escaneado" subtitle={`${reading.infrastructure.distribution_name ? reading.infrastructure.distribution_name+' · ' : ''}${reading.infrastructure.location} · ${reading.infrastructure.shelf_count} góndolas · Ancho total ${reading.infrastructure.width_cm/100} m`}><ol className="reading-span-members">{reading.infrastructure.members.map(member=><li key={member.point_id}>Posición {member.location_position}: {member.label || member.type_name} · {member.type_name} · {member.width_cm} cm</li>)}</ol><p className="sb-hint">Ubicación, góndolas y medidas registradas al realizar esta medición.</p></Card>}
    {reading.infrastructure?.registered_shelf && <Card title={'Góndola: '+reading.infrastructure.registered_shelf.name} subtitle={'Tipo '+reading.infrastructure.registered_shelf.type_name+' · Incorporada al sistema'}><p>La medición está vinculada a esta góndola. Se conservan los datos originales de la captura manual.</p></Card>}
    {reading.infrastructure?.captureMode==='manual' && reading.infrastructure.manual_description && <Card title="Captura manual" subtitle={`${reading.infrastructure.manual_type?.name || 'Sin tipo de referencia'} · ${reading.infrastructure.shelf_count || 1} góndola(s)${reading.linear_meters!=null ? ' · Ancho total '+reading.linear_meters+' m' : ''}`}><p>{reading.infrastructure.manual_description}</p></Card>}
    <ScoreBreakdown reading={reading}/>
    {s.findings?.length > 0 && <Card title="Hallazgos"><ul className="sb-findings">{s.findings.map((f, i) => <li key={i}>{f}</li>)}</ul></Card>}
    <Card className="measurement-photos" title={`Fotos (${reading.image_urls?.length || 0})`} subtitle={photoLegend}>
      <div className={precision?.total ? 'sb-pm-layout' : undefined}>
        <div className="sb-photos" style={{'--nv-photos': Math.max(1, reading.image_urls?.length || 0)}}>{(reading.image_urls || []).map((url, i) => <Photo key={url} url={url} index={i} engineImage={images[i]} products={products}
          precision={precisionOverlay}/>)}</div>
        {precision?.total > 0 && <PrecisionPanel summary={precision}/>}
      </div>
    </Card>
    <div className="sb-tabs" role="group" aria-label="Detalle">
      {[['productos', `Productos (${products.length})`], ['planograma', 'Planograma'], ['reposicion', 'Reposición']].map(([id, label]) =>
        <button key={id} type="button" aria-pressed={tab === id} onClick={() => setTab(id)}>{label}</button>)}
    </div>
    {tab === 'productos' && <Card body={false} title="Productos detectados" actions={can(user, 'train') && reading.needs_review > 0 && <button type="button" onClick={onConfirmGo}>Revisar {reading.needs_review} recortes</button>}>
      {products.length ? <div className="sb-table"><SortableTable><thead><tr><th>Producto</th><th>Nivel / pos.</th><th className="sb-num">Caras</th><th>Estado</th><th className="sb-num">Confianza</th></tr></thead><tbody>
        {products.map((p, i) => {
          // El motor titula los sin-match con su texto OCR (útil para revisión); para el analista
          // ese texto no es un nombre: la fila dice "producto no identificado" y el OCR va de nota.
          const unmatched = p.match_status === 'unmatched';
          const title = unmatched ? 'producto no identificado' : p.product;
          const note = unmatched
            ? (p.product && p.product !== 'producto no identificado' ? `texto leído: ${p.product}` : '')
            : [p.brand, p.category].filter(Boolean).join(' · ');
          return <tr key={i}><td><b>{title}</b>{note && <small>{note}</small>}</td>
          <td>{p.shelf_level} / {p.position_index}{p.planogram_band != null && <small>planograma: banda {p.planogram_band} · {p.planogram_position}{p.planogram_other_level ? ' (otra repisa)' : ''}</small>}</td><td className="sb-num">{p.facings}</td>
          <td><StatusPill status={p.planogram_status || p.match_status}/>{p.needs_review && <> <Pill kind="warn">Confianza limitada</Pill></>}</td>
          <td className="sb-num">{typeof p.confidence === 'number' ? Math.round(p.confidence * 100) + ' %' : '—'}</td></tr>;
        })}
      </tbody></SortableTable></div> : <Empty>El motor no detectó productos en esta lectura.</Empty>}
    </Card>}
    {tab === 'planograma' && (c ? <Card body={false} title={c.planogram_name} subtitle={`${c.items?.length || 0} posiciones · ${c.items_missing_price || 0} sin precio`}>
      <div className="sb-table"><SortableTable><thead><tr><th>Posición</th><th>Producto</th><th>Encontrado en</th><th className="sb-num">Esperadas</th><th className="sb-num">Detectadas</th><th>Estado</th><th className="sb-num">Precio</th></tr></thead><tbody>
        {(c.items || []).map(item => <tr key={item.planogram_item_id}><td>{item.section_label} · banda {item.band} · {item.position_in_section}</td>
          <td><b>{item.title}</b>{item.tag && <small>{item.tag}</small>}</td>
          <td>{item.found_level != null ? `nivel ${item.found_level} · pos. ${item.found_position ?? '—'}` : '—'}</td>
          <td className="sb-num">{item.expected_facings}</td><td className="sb-num">{item.detected_facings}</td>
          <td><StatusPill status={item.status}/>{item.otro_nivel && <> <Pill kind="warn">Otra repisa</Pill></>}{item.orden_incorrecto && <> <Pill kind="warn">Fuera de orden</Pill></>}</td><td className="sb-num">{clp(item.price_clp)}</td></tr>)}
      </tbody></SortableTable></div>
      {c.foreign_products?.length > 0 && <div className="sb-card-body"><h3>Productos fuera de planograma</h3><p>{c.foreign_products.map(f => f.product).join(' · ')}</p></div>}
    </Card> : <Card className="measurement-planogram-state" title={hasPlan ? `Planograma asociado${reference?.name ? ' · '+reference.name : ''}` : 'Sin planograma asociado'}><p>{planMessage}</p>{missingPositions && <p className="sb-hint">{reference.position_count} posiciones · {reference.expected_facings} caras esperadas en la referencia de captura.</p>}</Card>)}
    {tab === 'reposicion' && <Card body={false} title="Reposición sugerida" subtitle="Posiciones faltantes o bajo lo esperado, prioridad TOP y lanzamientos primero.">
      {c?.replenishment?.length ? <div className="sb-table"><SortableTable><thead><tr><th>Producto</th><th>Posición</th><th className="sb-num">Faltan</th><th className="sb-num">Valor</th><th>Estado</th></tr></thead><tbody>
        {c.replenishment.map(item => <tr key={item.planogram_item_id}><td><b>{item.title}</b>{item.tag && <small>{item.tag}</small>}</td><td>{item.section_label} · {item.position_in_section}</td>
          <td className="sb-num">{item.deficit}</td><td className="sb-num">{clp(item.deficit_value_clp)}</td><td><StatusPill status={item.status}/></td></tr>)}
      </tbody></SortableTable></div> : <Empty>{c ? 'No hay posiciones por reponer en esta lectura.' : planMessage}</Empty>}
    </Card>}
    {reading.infrastructure?.category && <p className="sb-hint">{reading.infrastructure.category} · {reading.infrastructure.subcategories?.join(', ') || reading.infrastructure.subcategory || 'Todas las subcategorías'}{reading.infrastructure.captureMode === 'manual' ? ` · ${reading.linear_meters == null ? 'Ancho no informado' : 'Ancho manual '+reading.linear_meters+' m'}` : ''}</p>}
    {reading.infrastructure?.captureMode === 'manual' && reading.infrastructure.depths?.length > 0 && <p className="sb-hint">{reading.infrastructure.depths.length} niveles · {reading.infrastructure.depths.map((depth,index) => `Nivel ${index+1}: ${depth} cm de profundidad`).join(' · ')}</p>}
    <Card title="Capacidad máxima por dimensiones" subtitle={`Margen adicional de profundidad ${reading.capacity?.dimensionMarginPct ?? '—'} %. La capacidad teórica no confirma existencias ni unidades ocultas.`}>
      {reading.capacity?.products?.length ? <div className="sb-table"><SortableTable><thead><tr><th>Producto</th><th>Nivel / posición</th><th>Profundidad cm</th><th>Espesor cm</th><th>Máximo por cara</th><th>Máximo total</th></tr></thead><tbody>
        {reading.capacity.products.map((item,index) => <tr key={index}><td>{item.product}<small>{item.matchReason}</small></td><td>{item.level} / {item.position}</td><td>{item.depthCm ?? '—'}</td><td>{item.thicknessCm ?? '—'}</td><td>{item.unitsPerFacing ?? '—'}</td><td>{item.maximumUnits ?? '—'}</td></tr>)}
      </tbody></SortableTable></div> : <p className="sb-hint">Esta captura no tiene profundidades por nivel registradas.</p>}
    </Card>
    <div className="reading-actions">
    {error && <div className="sb-error" role="alert">{error}</div>}
    {showExport && can(user, 'read') && <div className="sb-actions"><button type="button" disabled={busy} onClick={async () => {
      setBusy(true); setError('');
      try { await download(`/api/readings/${reading.id}/report.xlsx`, `Salcobrand_Medicion_${reading.id}.xlsx`); }
      catch (exception) { setError(exception.message); } finally { setBusy(false); }
    }}>Descargar Excel de esta medición</button></div>}
    <div className="sb-actions" style={{justifyContent: 'space-between'}}>
      <span className="sb-hint">Lectura #{reading.id} · {fmt.dateTime(reading.created_at)}{reading.engine?.version ? ` · motor ${reading.engine.version} (${Math.round((reading.engine.elapsed_ms || 0) / 1000)} s)` : reading.engine?.elapsed_ms ? ` · motor (${Math.round(reading.engine.elapsed_ms / 1000)} s)` : ''}</span>
      {can(user, 'manage') && <button className="remove" type="button" disabled={busy} onClick={remove}>Eliminar lectura</button>}
    </div>
    </div>
    <MeasurementReview key={reading.id} reading={{...reading, review}} user={user} onSaved={updated => {setReview(updated); onReviewChanged?.(updated);}}/>
  </>;
}
