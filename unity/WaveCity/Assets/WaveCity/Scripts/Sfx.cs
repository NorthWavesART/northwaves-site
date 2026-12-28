// Wave City - all sound is synthesised at start-up (no audio files).
using System;
using System.Collections.Generic;
using UnityEngine;

namespace WaveCity
{
    public sealed class Sfx
    {
        const int SR = 44100;
        readonly AudioSource one, eng, sir;
        readonly Dictionary<string, AudioClip> clips = new Dictionary<string, AudioClip>();
        readonly System.Random rnd = new System.Random(7);
        public bool on = true;

        public Sfx(GameObject host)
        {
            one = host.AddComponent<AudioSource>(); one.spatialBlend = 0; one.playOnAwake = false;
            eng = host.AddComponent<AudioSource>(); eng.spatialBlend = 0; eng.loop = true; eng.volume = 0; eng.playOnAwake = false;
            sir = host.AddComponent<AudioSource>(); sir.spatialBlend = 0; sir.loop = true; sir.volume = 0; sir.playOnAwake = false;
            clips["shot"] = Noise("shot", .16f, 2600, 700, .9f, 18);
            clips["crash"] = Noise("crash", .32f, 520, 0, 1f, 9);
            clips["thud"] = Noise("thud", .13f, 260, 0, 1f, 22);
            clips["door"] = Noise("door", .1f, 700, 0, .8f, 30);
            clips["boom"] = Mix("boom", Noise("b1", .95f, 320, 0, 1f, 4), Tone("b2", .6f, 0, t => Mathf.Lerp(120, 30, t / .6f), .8f, 4, 0));
            clips["pick"] = Tone("pick", .18f, 0, t => Mathf.Lerp(880, 1320, t / .18f), .35f, 14, 0);
            clips["fail"] = Tone("fail", .7f, 1, t => Mathf.Lerp(220, 80, t / .7f), .3f, 3, 0);
            clips["pass"] = Tone("pass", .72f, 2, t => t < .14f ? 523 : t < .28f ? 659 : Mathf.Lerp(784, 1046, (t - .28f) / .3f), .3f, 0, .45f);
            eng.clip = Tone("engine", 1f, 1, t => 55, .5f, 0, 0, 380); sir.clip = Tone("siren", .9f, 3, t => t < .45f ? 660 : 880, .25f, 0, 0);
            eng.Play(); sir.Play();
        }

        AudioClip Clip(string name, float[] d) { var c = AudioClip.Create(name, d.Length, 1, SR, false); c.SetData(d, 0); return c; }

        /// <summary>Filtered noise burst with exponential decay.</summary>
        AudioClip Noise(string name, float dur, float lowpass, float highpass, float vol, float decay)
        {
            int n = (int)(dur * SR); var d = new float[n]; float lp = 0, hp = 0, a = 1 - Mathf.Exp(-2 * Mathf.PI * lowpass / SR), b = highpass > 0 ? 1 - Mathf.Exp(-2 * Mathf.PI * highpass / SR) : 0;
            for (int i = 0; i < n; i++)
            {
                float x = (float)rnd.NextDouble() * 2 - 1; lp += (x - lp) * a; float y = lp;
                if (b > 0) { hp += (y - hp) * b; y -= hp; }
                float t = (float)i / SR; d[i] = y * vol * 2.2f * Mathf.Exp(-decay * t) * Mathf.Min(1, (n - i) / 400f);
            }
            return Clip(name, d);
        }

        /// <summary>wave: 0 sine, 1 saw, 2 triangle, 3 square. hold = seconds at full level before the fade.</summary>
        AudioClip Tone(string name, float dur, int wave, Func<float, float> freq, float vol, float decay, float hold, float lowpass = 0)
        {
            int n = (int)(dur * SR); var d = new float[n]; double ph = 0; float lp = 0, a = lowpass > 0 ? 1 - Mathf.Exp(-2 * Mathf.PI * lowpass / SR) : 1;
            for (int i = 0; i < n; i++)
            {
                float t = (float)i / SR; ph += freq(t) / SR; float p = (float)(ph - Math.Floor(ph)), x;
                switch (wave) { case 1: x = p * 2 - 1; break; case 2: x = 1 - 4 * Mathf.Abs(p - .5f); break; case 3: x = p < .5f ? 1 : -1; break; default: x = Mathf.Sin(p * Mathf.PI * 2); break; }
                lp += (x - lp) * a;
                float env = decay > 0 ? Mathf.Exp(-decay * t) : hold > 0 ? Mathf.Clamp01((dur - t) / Mathf.Max(.01f, dur - hold)) : 1;
                d[i] = lp * vol * env;
            }
            return Clip(name, d);
        }

        AudioClip Mix(string name, AudioClip a, AudioClip b)
        {
            var da = new float[a.samples]; var db = new float[b.samples]; a.GetData(da, 0); b.GetData(db, 0);
            var d = new float[Mathf.Max(da.Length, db.Length)];
            for (int i = 0; i < d.Length; i++) d[i] = Mathf.Clamp((i < da.Length ? da[i] : 0) + (i < db.Length ? db[i] : 0), -1, 1);
            return Clip(name, d);
        }

        public void Play(string type, float vol)
        {
            AudioClip c;
            if (on && clips.TryGetValue(type, out c)) one.PlayOneShot(c, Mathf.Clamp01(vol) * .8f);
        }

        public void Sync(bool live, float carSpeed, bool inCar, bool siren, float dt)
        {
            float ev = on && live && inCar ? .22f : 0, sv = on && live && siren ? .07f : 0;
            eng.volume = Mathf.MoveTowards(eng.volume, ev, dt * 2); sir.volume = Mathf.MoveTowards(sir.volume, sv, dt * 1.5f);
            eng.pitch = Mathf.Lerp(eng.pitch, (52 + carSpeed * .42f) / 55f, Mathf.Min(1, dt * 10));
        }
    }
}
