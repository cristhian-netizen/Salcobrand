'use client';
import ShelfPhoto from '../management/ShelfPhoto';

export default function ShelfTypeDetails({shelf,title='Tipo de góndola'}) {
  if (!shelf) return null;
  return <section className="full shelf-type-reference" aria-label={title || 'Referencia del tipo de góndola'}>
    {title && <h3>{title}</h3>}
    <div className="scan-shelf-details">
      <ShelfPhoto photo={shelf.photo} name={shelf.name}/>
      <div><strong>{shelf.name}</strong>{shelf.kind && <p>{shelf.kind}</p>}
        <p>Ancho {shelf.width_cm} cm · Alto {shelf.height_cm ?? 'sin especificar'}{shelf.height_cm ? ' cm' : ''} · {shelf.depths.length} {shelf.depths.length===1?'nivel':'niveles'}</p>
        <ul>{shelf.depths.map((depth,index)=><li key={index}>Nivel {index+1} · Profundidad {depth} cm</li>)}</ul>
      </div>
    </div>
  </section>;
}
