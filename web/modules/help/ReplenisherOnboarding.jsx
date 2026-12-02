'use client';
import {useEffect, useRef, useState} from 'react';
import {ONBOARDING, CHAPTER_VIEWS, formatTime, normalizeProgress, progressKey} from './onboarding.mjs';
import {labelOf} from '../navigation/modules.mjs';

export default function ReplenisherOnboarding({user, go}) {
  const video = useRef(null), pendingTime = useRef(null);
  const [selected, setSelected] = useState(0);
  const [completed, setCompleted] = useState([]);
  const [time, setTime] = useState(0);
  const [ready, setReady] = useState(false);
  const [failure, setFailure] = useState(false);
  const key = progressKey(user), chapter = ONBOARDING.chapters[selected];
  useEffect(() => {
    try {
      const saved = normalizeProgress(JSON.parse(localStorage.getItem(key) || 'null'));
      setCompleted(saved.completed); setTime(saved.time); pendingTime.current = saved.time;
      setSelected(Math.max(0, ONBOARDING.chapters.findIndex(item => saved.time >= item.start && saved.time < item.end)));
    } catch {}
    setReady(true);
  }, [key]);
  useEffect(() => {
    if (ready) try {localStorage.setItem(key, JSON.stringify({completed, time}));} catch {}
  }, [key, ready, completed, time]);
  function restorePosition() {
    if (pendingTime.current != null && video.current) {
      if (Math.abs(video.current.currentTime - pendingTime.current) > 0.01) video.current.currentTime = pendingTime.current;
      pendingTime.current = null;
    }
  }
  function choose(index, play = false) {
    const start = ONBOARDING.chapters[index].start;
    setSelected(index); setTime(start); pendingTime.current = start;
    if (video.current?.readyState >= 1) restorePosition();
    if (play) video.current?.play().catch(() => {});
  }
  function updateTime() {
    const current = video.current.currentTime;
    setTime(current);
    const index = ONBOARDING.chapters.findIndex(item => current >= item.start && current < item.end);
    if (index >= 0) setSelected(index);
  }
  function reset() {
    video.current?.pause(); setCompleted([]); choose(0); video.current?.load();
  }
  return <section className="replenisher-onboarding" aria-labelledby="replenisher-guide-title">
    <div className="onboarding-intro"><div>
      <span className="eyebrow">Empieza aquí · Guía para Reponedores</span>
      <h2 id="replenisher-guide-title">Tu primera medición, paso a paso</h2>
      <p>Un video en español con {ONBOARDING.chapters.length} capítulos para aprender a capturar, consultar tus resultados y seguir la revisión del analista.</p>
      <div className="onboarding-badges"><span>{formatTime(ONBOARDING.duration)} min</span><span>Con voz y subtítulos</span><span>Demostración con datos de ejemplo</span></div>
    </div><button type="button" className="action" onClick={() => choose(selected, true)}>▶ Ver video guía</button></div>
    <div className="onboarding-grid">
      <div className="onboarding-watch">
        <video ref={video} controls playsInline preload="metadata" poster={ONBOARDING.poster} onLoadedMetadata={restorePosition} onTimeUpdate={updateTime} onError={() => setFailure(true)} aria-label="Video guía de la plataforma para Reponedores">
          <source src={ONBOARDING.video} type="video/mp4"/>
          <track kind="captions" src={ONBOARDING.captions} srcLang="es" label="Español" default/>
          <track kind="chapters" src={ONBOARDING.chapterTrack} srcLang="es" label="Capítulos"/>
          Tu navegador no reproduce este video. Puedes descargarlo o leer la transcripción.
        </video>
        {failure && <div className="sb-error" role="alert">No se pudo cargar el video. Puedes seguir los pasos o leer la transcripción.<button type="button" onClick={() => {setFailure(false); video.current?.load();}}>Reintentar video</button></div>}
        <div className="onboarding-step"><span className="eyebrow">Paso {selected + 1} de {ONBOARDING.chapters.length}</span><h3>{chapter.title}</h3><ul>{chapter.bullets.map(text => <li key={text}>{text}</li>)}</ul>
          <div className="sb-actions"><button type="button" onClick={() => setCompleted(current => current.includes(chapter.id) ? current : [...current, chapter.id])} disabled={completed.includes(chapter.id)}>{completed.includes(chapter.id) ? '✓ Paso repasado' : 'Ya entendí este paso'}</button><button type="button" className="link" disabled={user.read_only && CHAPTER_VIEWS[chapter.id] === 'escanear'} onClick={() => go(CHAPTER_VIEWS[chapter.id])}>Ir a {labelOf(CHAPTER_VIEWS[chapter.id])}</button>{selected < ONBOARDING.chapters.length - 1 && <button type="button" onClick={() => choose(selected + 1)}>Siguiente paso →</button>}</div>
        </div>
      </div>
      <aside className="onboarding-chapters" aria-label="Capítulos de la guía">
        <div className="onboarding-progress"><strong>{completed.length} de {ONBOARDING.chapters.length} pasos repasados</strong><progress max={ONBOARDING.chapters.length} value={completed.length} aria-label="Pasos repasados"/><small>Marca los pasos que ya revisaste. Tu avance se guarda en este dispositivo para tu cuenta.</small>{completed.length === ONBOARDING.chapters.length && <p role="status">✓ Guía completada</p>}</div>
        <ol>{ONBOARDING.chapters.map((item, index) => <li key={item.id}><button type="button" aria-current={index === selected ? 'step' : undefined} onClick={() => choose(index)}><span className="onboarding-step-number" aria-label={completed.includes(item.id) ? 'Repasado' : `Paso ${index + 1}`}>{completed.includes(item.id) ? '✓' : index + 1}</span><span>{item.title}<small>{formatTime(item.start)}</small></span></button></li>)}</ol>
        <button type="button" className="link" onClick={reset}>Reiniciar mi guía</button>
      </aside>
    </div>
    <details className="onboarding-transcript"><summary>Leer la transcripción completa</summary>{ONBOARDING.chapters.map((item,index) => <section key={item.id}><h3>{index + 1}. {item.title}</h3><p>{item.narration}</p></section>)}</details>
    <div className="onboarding-footer"><a href={ONBOARDING.video} download="Guia_Reponedor_Salcobrand.mp4">Descargar video guía</a><p>Tu perfil permite capturar y consultar tus mediciones. La aprobación o rechazo corresponde al Analista; el Administrador gestiona los locales y accesos.</p></div>
  </section>;
}
