import content from './replenisher-onboarding.json' with {type: 'json'};

export const ONBOARDING = content;
export const CHAPTER_VIEWS = {bienvenida: 'inicio', local: 'escanear', clasificacion: 'escanear', gondola: 'escanear', fotos: 'escanear', analizar: 'escanear', resultado: 'mediciones', seguimiento: 'mediciones', soporte: 'cuenta'};
export const formatTime = value => `${Math.floor(value / 60)}:${String(Math.floor(value % 60)).padStart(2, '0')}`;
export function progressKey(user) {
  return `${content.version}:${user.tenant?.id || 'portal'}:${user.username}`;
}
export function normalizeProgress(value) {
  const ids = new Set(content.chapters.map(chapter => chapter.id));
  return {
    completed: [...new Set(Array.isArray(value?.completed) ? value.completed.filter(id => ids.has(id)) : [])],
    time: Number.isFinite(value?.time) ? Math.max(0, Math.min(content.duration, value.time)) : 0,
  };
}
