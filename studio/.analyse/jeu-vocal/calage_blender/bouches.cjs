// SPDX-License-Identifier: Apache-2.0
'use strict'
// Adaptateur sans dépendance pour tech/animation.cjs, images d’origine 0.
// Dans la fonction qui choisit la bouche, les mouvements de l’interlocuteur
// doivent être évalués même quand le locuteur du plan est un autre personnage.
//
// const { bouche } = require('./bouches.cjs')
// let mp = bouche(timeline, k, frame, sm, amp, mouthIdx) ?? lipShape(k, talk, sm, amp, reaction)
//
// timeline doit avoir été calculée à la cadence du plateau (30 i/s).
function bouche(timeline, character, frame, smile = .075, amplitude = 1, mouthIdx) {
  const track = timeline.tracks?.[character]
  if (!track?.i[frame]) return null
  if (!mouthIdx) return track.atlas[frame]
  const pose = track.ph[frame]
  const gain = Math.max(0, amplitude)
  const opening = Math.min(pose === 'a' ? 1.1235 : 1.07, track.open[frame] * gain)
  return mouthIdx(character, pose, smile, opening)
}

function uv(timeline, index) {
  const { columns, rows, size } = timeline.atlas
  if (!Number.isInteger(index) || index < 0 || index >= size) throw new RangeError('case UV')
  return [(index % columns) / columns, 1 - (Math.floor(index / columns) + 1) / rows]
}

module.exports = { bouche, uv }
