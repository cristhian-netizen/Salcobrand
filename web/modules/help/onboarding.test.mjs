import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import {helpFor} from './helpContent.mjs';
import {allowed, visibleInSidebar} from '../navigation/modules.mjs';
import {can} from '../../lib/profiles.mjs';
import {ONBOARDING, CHAPTER_VIEWS, normalizeProgress, progressKey} from './onboarding.mjs';

test('Reponedor receives help and safe actions without gaining management, review or reporting', () => {
  const user = {role:'replenisher', username:'demo', tenant:{id:'salcobrand'}};
  const guide = helpFor(user);
  assert(allowed('ayuda', user.role)); assert(visibleInSidebar('ayuda', user.role));
  assert.equal(guide.role, 'replenisher'); assert(guide.photos);
  assert(guide.steps.length > 0);
  for (const step of guide.steps) assert(allowed(step.view, user.role));
  for (const view of Object.values(CHAPTER_VIEWS)) assert(allowed(view, user.role));
  for (const action of ['manage','review','train','dashboard','report','resolve']) assert(!can(user, action));
  for (const role of ['admin','analyst','viewer']) assert(helpFor({role}));
  assert.equal(helpFor({...user, portal_access:false}), null);
});

test('Personal progress is isolated by account and tenant and rejects invalid saved values', () => {
  const user = {username:'one',tenant:{id:'one'}};
  assert.notEqual(progressKey(user), progressKey({...user,username:'two'}));
  assert.notEqual(progressKey(user), progressKey({...user,tenant:{id:'two'}}));
  assert.deepEqual(normalizeProgress(null), {completed:[],time:0});
  assert.deepEqual(normalizeProgress({completed:['bienvenida','bienvenida','invalid'],time:Infinity}), {completed:['bienvenida'],time:0});
  assert.equal(normalizeProgress({time:-5}).time,0);
  assert.equal(normalizeProgress({time:99999}).time,ONBOARDING.duration);
});

test('Video chapters and accessible tracks exist and cover the guide in order', () => {
  assert.equal(ONBOARDING.chapters.length,9);
  let end = 0;
  for (const chapter of ONBOARDING.chapters) {
    assert(chapter.start >= end - .002); assert(chapter.end > chapter.start);
    assert(chapter.narration && chapter.bullets.length === 3 && CHAPTER_VIEWS[chapter.id]);
    end = chapter.end;
  }
  assert(Math.abs(end - ONBOARDING.duration)<1);
  for (const asset of ['video','poster','captions','chapterTrack']) {
    assert(ONBOARDING[asset].startsWith('/help/replenisher/'));
    const file = new URL('../../public'+ONBOARDING[asset], import.meta.url);
    assert(fs.statSync(file).size > 50);
    if (asset.endsWith('Track') || asset==='captions') assert(fs.readFileSync(file,'utf8').startsWith('WEBVTT'));
  }
});
