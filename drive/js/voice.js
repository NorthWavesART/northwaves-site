// Solvik - recorded voices. Every sentence is one clip; a line is put together from its sentences, so names and places fit in.
// A pack holds one voice in one language: 4 bytes length, a JSON table {sentence: [start, size]}, then the clips (mp3).
'use strict';
{
const S = window.SIM, { clamp } = S, V = S.voice = { packs: {}, base: window.SIM.voiceBase || 'voices/' };
/** the sentences of a line, in the form they are stored under */
V.cut = tx => (tx.replace(/\s*…\s*/g, '. ').replace(/^[. ]+/, '').match(/[^.!?:]+[.!?:]*/g) || []).map(s => s.trim()).filter(s => /[a-zåäö0-9]/i.test(s));
const name = (v, li) => v.replace('Original_Swedish_', 'v') + (li ? 'en' : 'sv');
/** start fetching a voice; the answer is the pack, or null while it is on its way */
V.load = (v, li) => { const k = name(v, li), p = V.packs[k]; if (p) return p.ok ? p : null; const q = V.packs[k] = { ok: false, bad: false, clips: new Map() }; fetch(V.base + k + '.bin').then(r => { if (!r.ok) throw new Error(r.status); return r.arrayBuffer(); }).then(b => { const n = new DataView(b).getUint32(0, true); q.t = JSON.parse(new TextDecoder().decode(new Uint8Array(b, 4, n))); q.b = b; q.o = 4 + n; q.ok = true; }).catch(() => { q.bad = true; }); return null; };
V.wait = (v, li) => { const p = V.packs[name(v, li)]; return !!p && !p.ok && !p.bad; };
V.has = (v, li, tx) => { const p = V.load(v, li); return !!p && V.cut(tx).every(s => p.t[s]); };
/** loudness sixty times a second, for the mouth */
const loud = a => { const d = a.getChannelData(0), h = a.sampleRate / 60, n = Math.ceil(d.length / h), o = new Float32Array(n); let m = 1e-4; for (let i = 0; i < n; i++) { let s = 0, k = 0; for (let j = i * h | 0; j < Math.min(d.length, (i + 1) * h); j += 2) { s += d[j] * d[j]; k++; } o[i] = Math.sqrt(s / Math.max(1, k)); m = Math.max(m, o[i]); } for (let i = 0; i < n; i++) o[i] = clamp((o[i] / m - .06) * 1.5, 0, 1); return o; };
const clip = (p, c, s) => { let q = p.clips.get(s); if (!q) { const [a, n] = p.t[s]; q = new Promise((ok, no) => { const r = c.decodeAudioData(p.b.slice(p.o + a, p.o + a + n), ok, no); if (r && r.catch) r.catch(no); }).then(a => ({ a, e: loud(a) })); p.clips.set(s, q); if (p.clips.size > 60) p.clips.delete(p.clips.keys().next().value); } return q; };
/** say a line. Returns a handle with the time passed, the mouth, the place of the voice and a stop */
V.play = (v, li, tx, o) => { const A = S.audio, c = A.ctx, p = V.load(v, li), L = V.cut(tx), h = { ready: false, end: false, jaw: 0, dur: 0, src: [], gain: c.createGain(), pan: c.createStereoPanner ? c.createStereoPanner() : null, lp: c.createBiquadFilter() };
  h.lp.type = 'lowpass'; h.lp.frequency.value = o.phone ? 3100 : 9000; h.gain.gain.value = o.vol; let last = h.gain; h.lp.connect(h.gain); if (o.phone) { const hp = c.createBiquadFilter(); hp.type = 'highpass'; hp.frequency.value = 420; hp.Q.value = .9; hp.connect(h.lp); h.in = hp; } else h.in = h.lp; if (h.pan) { last.connect(h.pan); last = h.pan; } last.connect(A.voiceOut || c.destination);
  if (o.room) { const d = c.createDelay(.1), w = c.createGain(), f = c.createBiquadFilter(); d.delayTime.value = .031; w.gain.value = .3; f.type = 'lowpass'; f.frequency.value = 2400; h.lp.connect(d); d.connect(f); f.connect(w); w.connect(d); w.connect(h.gain); h.tail = [d, w]; }
  Promise.all(L.map(s => clip(p, c, s))).then(C => { if (h.end) return; let t = c.currentTime + .03; h.t0 = t; h.seg = C.map((q, i) => { const s = c.createBufferSource(), r = { t, e: q.e, r: o.rate }; s.buffer = q.a; s.playbackRate.value = o.rate; s.connect(h.in); s.start(t); h.src.push(s); t += q.a.duration / o.rate + (/[,:]$/.test(L[i]) ? .1 : .2); return r; }); h.dur = t - h.t0 - .1; h.ready = true; }).catch(() => { h.bad = h.end = true; });
  h.at = () => h.ready ? c.currentTime - h.t0 : 0;
  h.step = () => { if (!h.ready) return; const t = c.currentTime; if (t - h.t0 > h.dur) { h.stop(); return; } let j = 0; for (const s of h.seg) { const i = (t - s.t) * s.r * 60 | 0; if (t >= s.t && i < s.e.length) j = s.e[i]; } h.jaw += (j - h.jaw) * .55; };
  h.place = (vol, x, far) => { const t = c.currentTime; h.gain.gain.setTargetAtTime(vol, t, .06); if (h.pan) h.pan.pan.setTargetAtTime(x, t, .06); if (!o.phone) h.lp.frequency.setTargetAtTime(clamp(11000 - far * 550, 2200, 11000), t, .1); };
  h.stop = () => { if (h.done) return; h.done = h.end = true; h.jaw = 0; h.gain.gain.setTargetAtTime(0, c.currentTime, .015); for (const s of h.src) try { s.stop(c.currentTime + .08); } catch (e) { } setTimeout(() => { try { h.gain.disconnect(); h.lp.disconnect(); if (h.tail) h.tail.forEach(n => n.disconnect()); } catch (e) { } }, 250); };
  return h; };
}
