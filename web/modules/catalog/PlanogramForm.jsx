'use client';
import SortableTable from '../tables/SortableTable';

import { useState } from 'react';
import { SaveForm, StatusField, enc, sortByName, alphabetical } from '../management/shared';
import ReferenceField from './ReferenceField';
import { detectedRows, cleanRow } from './detected-positions.mjs';
import { api } from '../../lib/sb';
import { useApi, Loading, ErrorBox } from '../sb/ui';

const productLabel = (p) =>
  `${p.name} · ${p.subBrand} · ${p.quantity} ${p.saleUnit}`;
export default function PlanogramEditor(props) {
  const record = useApi(
    () =>
      props.plan.id
        ? api('/api/admin/catalog/planograms/' + enc(props.plan.id))
        : Promise.resolve(props.plan),
    [props.plan.id],
  );
  if (record.loading) return <Loading />;
  if (record.error)
    return <ErrorBox error={record.error} onRetry={record.reload} />;
  return <PlanogramForm {...props} plan={record.data} />;
}

function PlanogramForm({ plan, catalog, onSaved, onClose }) {
  const [processing, setProcessing] = useState(false);
  const [form, setForm] = useState({
    category: '',
    subcategories: [],
    name: '',
    shelf_count:1,
    store_code: '',
    status: 'Activo',
    description: '',
    photo: '',
    document: '',
    document_name: '',
    document_page: 1,
    document_pages: 0,
    position_mode: 'faces',
    positionRows: [],
    ...plan,
  });
  const products = sortByName(catalog.products);
  const categories=catalog.classification.categories;
  const categoryChoices=alphabetical(Object.keys(categories));
  const subcategoryChoices=alphabetical(categories[form.category] || []);
  const field = (key) => ({
    value: form[key],
    onChange: (e) => setForm({ ...form, [key]: e.target.value }),
  });
  function updateRow(index, values) {
    setForm((current) => ({
      ...current,
      positionRows: current.positionRows.map((r, i) =>
        i === index ? { ...r, ...values } : r,
      ),
    }));
  }
  function selectProduct(index, value) {
    const product = products.find((p) => p.id === value);
    if (product)
      updateRow(index, {
        productId: product.id,
        sku: product.sku,
        barcode: product.barcode,
        legacy_item_id: null,
        legacy_title: '',
      });
    else if (!value.startsWith('legacy:'))
      updateRow(index, {
        productId: '',
        sku: '',
        barcode: '',
        legacy_item_id: null,
        legacy_title: '',
      });
  }
  function payload() {
    if (processing) throw Error('Espera a que termine de cargar el archivo.');
    if (Object.keys(catalog.classification.categories).length && !form.category) throw Error('Selecciona una categoría.');
    if (!form.category || form.subcategories.length!==1 || !subcategoryChoices.includes(form.subcategories[0])) throw Error('Selecciona una subcategoría de la categoría elegida.');
    const result = Object.fromEntries(
      [
        'category',
        'subcategories',
        'name',
        'shelf_count',
        'status',
        'description',
        'photo',
        'document',
        'document_name',
        'document_page',
        'position_mode',
      ].map((k) => [k, form[k]]),
    );
    result.shelf_count=Number(form.shelf_count);
    result.positionRows = form.positionRows.map((r) => ({
      ...cleanRow(r),
      level: Number(r.level),
      position: Number(r.position),
      faces: Number(r.faces),
    }));
    if (plan.id) result.version = plan.version;
    return result;
  }
  return (
    <SaveForm
      path={
        '/api/admin/catalog/planograms' + (plan.id ? '/' + enc(plan.id) : '')
      }
      method={plan.id ? 'PATCH' : 'POST'}
      payload={payload}
      onSaved={onSaved}
      onClose={onClose}
    >
      <label>
        Nombre del planograma
        <input required maxLength={150} {...field('name')} />
      </label>
      <StatusField
        value={form.status}
        onChange={(status) => setForm({ ...form, status })}
      />
      <label>Góndolas que cubre el planograma<input type="number" min="1" max="30" step="1" required {...field('shelf_count')}/></label>
      <p className="sb-hint">Las posiciones del planograma deben describir el tramo completo. Una referencia de una góndola no se repetirá automáticamente para comparar varias.</p>
      <label>Categoría<select required value={form.category} onChange={e=>setForm({...form,category:e.target.value,subcategories:[]})}><option value="">Seleccionar categoría</option>{categoryChoices.map(category=><option key={category} value={category}>{category}</option>)}</select></label>
      <label>Subcategoría del planograma<select required disabled={!form.category || !subcategoryChoices.length} value={form.subcategories.length===1?form.subcategories[0]:''} onChange={e=>setForm({...form,subcategories:e.target.value?[e.target.value]:[]})}><option value="">{!form.category?'Selecciona primero una categoría':subcategoryChoices.length?'Seleccionar subcategoría':'Sin subcategorías configuradas'}</option>{subcategoryChoices.map(subcategory=><option key={subcategory} value={subcategory}>{subcategory}</option>)}</select></label>
      {plan.subcategories?.length>1&&<p className="full sb-hint">Este registro anterior tiene varias subcategorías. Selecciona una para utilizar la asignación compartida.</p>}
      {!!plan.assigned_count&&<p className="full sb-hint">Los cambios se aplicarán a las próximas mediciones de los {plan.assigned_count} PDV asignados. Las mediciones anteriores se conservan.</p>}
      <p className="full sb-hint">Guarda el planograma y usa «Asignar a PDV» para seleccionar uno o varios locales.</p>
      <label className="full">
        Descripción
        <textarea maxLength={2000} {...field('description')} />
      </label>
      <ReferenceField
        pdf
        value={form}
        onChange={(value) => setForm((current) => ({ ...current, ...value }))}
        onBusy={setProcessing}
      />
      {form.detected && (
        <div className="full ct-detected">
          {form.detected.positionRows?.length ? (
            <>
              <p className="sb-hint">
                Estructura detectada en el PDF: {form.detected.bands} nivel
                {form.detected.bands === 1 ? '' : 'es'} ·{' '}
                {form.detected.positionRows.length} posiciones (
                {form.detected.matched} con producto del maestro,{' '}
                {form.detected.unmatched} por asignar).
                {form.positionRows.length
                  ? ` Al usarlas se reemplazan las ${form.positionRows.length} filas actuales.`
                  : ''}
              </p>
              <div className="sb-actions">
                <button
                  type="button"
                  onClick={() =>
                    setForm((current) => ({
                      ...current,
                      positionRows: detectedRows(current.detected),
                      position_mode: 'products',
                      detected: null,
                    }))
                  }
                >
                  Usar posiciones detectadas
                </button>
                <button
                  type="button"
                  onClick={() =>
                    setForm((current) => ({ ...current, detected: null }))
                  }
                >
                  Descartar detección
                </button>
              </div>
            </>
          ) : (
            <p className="sb-hint">
              No se detectaron posiciones de productos en el PDF (formato
              distinto al planograma de Salcobrand o PDF escaneado). Puedes
              cargar las posiciones manualmente.
            </p>
          )}
        </div>
      )}
      <fieldset className="full ct-distribution">
        <legend>Posiciones de productos</legend>
        <p className="sb-hint">
          {form.position_mode === 'products'
            ? 'Se conserva la numeración por producto del planograma importado. Las caras indican la cantidad esperada en cada posición.'
            : 'Nivel 1 arriba, posición 1 a la izquierda. Cada cara ocupa una posición.'}{' '}
          Un pack es una presentación.
        </p>
        <div className="sb-actions">
          <button
            type="button"
            onClick={() =>
              setForm({
                ...form,
                positionRows: [
                  ...form.positionRows,
                  {
                    level: 1,
                    position: 1,
                    faces: 1,
                    productId: '',
                    sku: '',
                    barcode: '',
                  },
                ],
              })
            }
          >
            Añadir producto
          </button>
        </div>
        <div className="sb-table ct-positions">
          <SortableTable>
            <thead>
              <tr>
                <th>Nivel ↓</th>
                <th>Producto</th>
                <th>
                  {form.position_mode === 'products'
                    ? 'Posición de producto →'
                    : 'Posición inicial →'}
                </th>
                <th>Código/SKU</th>
                <th>Código de barras</th>
                <th>Caras</th>
                <th>Acción</th>
              </tr>
            </thead>
            <tbody>
              {form.positionRows.map((row, index) => (
                <tr key={index}>
                  <td>
                    <input
                      aria-label={'Nivel fila ' + (index + 1)}
                      type="number"
                      min="1"
                      max="5000"
                      step="1"
                      required
                      value={row.level}
                      onChange={(e) =>
                        updateRow(index, { level: e.target.value })
                      }
                    />
                  </td>
                  <td>
                    <select
                      aria-label={'Producto fila ' + (index + 1)}
                      required
                      value={
                        row.productId ||
                        (row.legacy_item_id
                          ? 'legacy:' + row.legacy_item_id
                          : '')
                      }
                      onChange={(e) => selectProduct(index, e.target.value)}
                    >
                      <option value="">Seleccionar producto</option>
                      {row.legacy_item_id && (
                        <option value={'legacy:' + row.legacy_item_id}>
                          {row.legacy_title} · Referencia anterior
                        </option>
                      )}
                      {products.map((p) => (
                        <option key={p.id} value={p.id}>
                          {productLabel(p)}
                        </option>
                      ))}
                    </select>
                    {row.detected_title && !row.productId && (
                      <small>Detectado en el PDF: {row.detected_title}</small>
                    )}
                  </td>
                  <td>
                    <input
                      aria-label={'Posición fila ' + (index + 1)}
                      type="number"
                      min="1"
                      max="5000"
                      step="1"
                      required
                      value={row.position}
                      onChange={(e) =>
                        updateRow(index, { position: e.target.value })
                      }
                    />
                  </td>
                  <td>
                    <input
                      aria-label={'Código/SKU fila ' + (index + 1)}
                      maxLength={80}
                      value={row.sku || ''}
                      onChange={(e) =>
                        updateRow(index, { sku: e.target.value })
                      }
                    />
                  </td>
                  <td>
                    <input
                      aria-label={'Código de barras fila ' + (index + 1)}
                      maxLength={80}
                      value={row.barcode || ''}
                      onChange={(e) =>
                        updateRow(index, { barcode: e.target.value })
                      }
                    />
                  </td>
                  <td>
                    <input
                      aria-label={'Caras fila ' + (index + 1)}
                      type="number"
                      min="1"
                      max="5000"
                      step="1"
                      required
                      value={row.faces}
                      onChange={(e) =>
                        updateRow(index, { faces: e.target.value })
                      }
                    />
                  </td>
                  <td>
                    <button
                      type="button"
                      onClick={() =>
                        setForm({
                          ...form,
                          positionRows: form.positionRows.filter(
                            (_, i) => i !== index,
                          ),
                        })
                      }
                    >
                      Quitar
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </SortableTable>
        </div>
      </fieldset>
    </SaveForm>
  );
}
