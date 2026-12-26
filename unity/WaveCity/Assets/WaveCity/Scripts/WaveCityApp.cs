// Wave City - entry point. Builds the whole game at run time from the Blender exports in
// Resources/, so it works in any scene: press Play and it starts.
using System.Collections.Generic;
using UnityEngine;
using WaveCity.Sim;

namespace WaveCity
{
    public sealed class WaveCityApp : MonoBehaviour
    {
        const string SaveKey = "wavecity-save-v1";
        static WaveCityApp inst;

        Game g; World w; GameInput input; Hud hud; Sfx sfx; CityView city; CameraRig rig; WorldFx fx; Camera cam;
        Transform dyn;
        readonly Dictionary<Car, CarView> carViews = new Dictionary<Car, CarView>();
        readonly Dictionary<Ped, PedView> pedViews = new Dictionary<Ped, PedView>();
        readonly Dictionary<string, Stack<CarView>> carPool = new Dictionary<string, Stack<CarView>>();
        readonly Dictionary<string, Stack<PedView>> pedPools = new Dictionary<string, Stack<PedView>>();
        void PoolPed(PedView v) { v.go.SetActive(false); Stack<PedView> st; if (!pedPools.TryGetValue(v.model, out st)) pedPools[v.model] = st = new Stack<PedView>(); st.Push(v); }
        PedView TakePed(string model) { Stack<PedView> st; return pedPools.TryGetValue(model, out st) && st.Count > 0 ? st.Pop() : new PedView(dyn, model); }
        readonly List<Car> goneCars = new List<Car>(); readonly List<Ped> gonePeds = new List<Ped>();
        List<Car> carsRef; PedView playerView; bool ready, lowSpec;

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.AfterSceneLoad)]
        static void Boot()
        {
            if (inst != null) return;
            var go = new GameObject("WaveCity");
            inst = go.AddComponent<WaveCityApp>();
        }

        void Awake()
        {
            if (inst != null && inst != this) { Destroy(gameObject); return; }
            inst = this;
            var data = Resources.Load<TextAsset>("Data/city");
            if (data == null) { Debug.LogError("Wave City: Resources/Data/city.txt is missing. Run Blender/build_assets.py."); enabled = false; return; }
            w = World.Parse(data.text);
            lowSpec = Application.isMobilePlatform;
            if (lowSpec) Application.targetFrameRate = 60;
            g = new Game(w) { lowSpec = lowSpec };
            g.loadRaw = () => PlayerPrefs.GetString(SaveKey, "");
            g.saveRaw = s => { PlayerPrefs.SetString(SaveKey, s); PlayerPrefs.Save(); };

            MaterialLib.Load(); ModelLib.Reset();
            // take over the scene's camera and lighting
            foreach (var l in Resources.FindObjectsOfTypeAll<Light>()) if (l.gameObject.scene.IsValid() && l.type == LightType.Directional) l.gameObject.SetActive(false);
            cam = Camera.main;
            if (cam == null) { var cgo = new GameObject("Main Camera"); cgo.tag = "MainCamera"; cam = cgo.AddComponent<Camera>(); }
            if (cam.GetComponent<AudioListener>() == null) cam.gameObject.AddComponent<AudioListener>();
            cam.nearClipPlane = .25f; cam.farClipPlane = 700; cam.fieldOfView = 58; cam.clearFlags = CameraClearFlags.Skybox; cam.allowHDR = true;

            var root = transform;
            dyn = new GameObject("Dynamic").transform; dyn.SetParent(root, false);
            Urp.Apply(cam, root, lowSpec);
            city = new CityView(root, w, cam);
            rig = new CameraRig(cam);
            input = new GameInput();
            fx = new WorldFx(dyn, w, g);
            hud = new Hud(g, input);
            sfx = new Sfx(cam.gameObject);
            playerView = new PedView(dyn, "ped_hero");

            hud.onNew = () => StartGame(false);
            hud.onContinue = () => StartGame(true);
            hud.onResume = () => hud.screen = Screen2.None;
            hud.onQuit = () => { g.NewWorld(false); g.mode = "title"; hud.screen = Screen2.Title; };
            hud.onSound = () => { sfx.on = !sfx.on; hud.soundOn = sfx.on; };
            hud.onPauseTap = () => { if (hud.screen == Screen2.None) hud.screen = Screen2.Pause; };
            hud.onCloseShop = () => { g.shopOpen = false; hud.screen = Screen2.None; };
            hud.onKeepPlaying = () => { g.showEnd = false; hud.screen = Screen2.None; };
            ready = true;
        }

        void StartGame(bool fromSave)
        {
            g.Begin(fromSave); rig.Snap(g); hud.screen = Screen2.None; hud.showMap = false;
        }

        void OnApplicationPause(bool paused) { if (paused && ready && g.mode != "title" && hud.screen == Screen2.None) hud.screen = Screen2.Pause; }

        void Update()
        {
            if (!ready) return;
            input.Poll();
            float frame = Mathf.Min(.1f, Time.unscaledDeltaTime);
            bool playing = g.mode != "title" && hud.screen == Screen2.None;
            var P = g.P;

            if (playing)
            {
                if (input.pauseDown) { if (hud.showMap) hud.showMap = false; else hud.screen = Screen2.Pause; }
                else if (input.mapDown) hud.showMap = !hud.showMap;
            }
            else if (hud.screen == Screen2.Pause && input.pauseDown) hud.screen = Screen2.None;
            else if (hud.screen == Screen2.Shop && input.pauseDown) { g.shopOpen = false; hud.screen = Screen2.None; }
            if (input.muteDown) { sfx.on = !sfx.on; hud.soundOn = sfx.on; }

            bool paused = hud.screen == Screen2.Pause || hud.screen == Screen2.Shop || hud.screen == Screen2.End;
            bool touch = input.touchMode, live = playing && !hud.showMap && g.mode == "play";
            var gi = g.inp; gi.Clear();
            gi.actionLabel = touch ? (P.car != null ? "EXIT" : "ENTER") : input.gamepad ? "Y" : "E";
            if (live)
            {
                bool car = P.car != null;
                gi.moveX = input.move.x; gi.moveY = input.move.y; gi.handbrake = input.handbrake;
                gi.stickTurns = touch && !car; gi.autoAim = touch || input.gamepad;
                if (car) { gi.gas = input.gas || (touch && hud.TouchFire); gi.brake = input.brake || (touch && hud.TouchBrake); }
                else { gi.fire = input.fire || (touch && hud.TouchFire); gi.sprint = input.sprint || (touch && hud.TouchBrake); }
                float lx = Mathf.Clamp(input.look.x, -120, 120), ly = Mathf.Clamp(input.look.y, -120, 120);
                if (!car) P.a = Game.Wrap(P.a + lx * .0032f);
                rig.pitch = Mathf.Clamp(rig.pitch - ly * .0016f, .05f, .9f);
                if (input.actionDown || (touch && hud.TouchActDown)) g.Action();
                if (input.weaponNext || (touch && hud.TouchWpnDown)) g.SwitchWeapon(1);
                if (input.weaponPrev) g.SwitchWeapon(-1);
                if (input.weaponSlot >= 0) g.SelectWeapon(input.weaponSlot);
            }

            if (!paused)
            {
                int steps = Mathf.Clamp(Mathf.CeilToInt(frame / .02f), 1, 5); float dt = frame / steps;
                for (int i = 0; i < steps; i++)
                {
                    g.Update(dt);
                    if (g.respawned) rig.Snap(g);
                    if (g.shopOpen || g.showEnd) break;
                }
            }
            if (g.shopOpen && hud.screen == Screen2.None) hud.screen = Screen2.Shop;
            if (g.showEnd && hud.screen == Screen2.None) hud.screen = Screen2.End;

            float vdt = paused ? 0 : frame;
            rig.Sync(g, paused ? 0 : frame);
            SyncViews(vdt);
            city.Sync(g, P.car != null && carViews.ContainsKey(P.car) ? carViews[P.car] : null, frame);
            fx.Sync(g, Time.unscaledTime);
            foreach (var e in g.sfxQueue) sfx.Play(e.type, e.vol);
            g.sfxQueue.Clear();
            bool siren = false;
            if (g.Stars > 0) foreach (var c in g.cars) if (c.driver == Driver.Cop && Game.Hyp(c.x - P.x, c.y - P.y) < 750) { siren = true; break; }
            sfx.Sync(g.mode != "title" && !paused, P.car != null ? P.car.Speed : 0, P.car != null, siren, frame);
            hud.Sync(rig.yaw, frame);

            bool lockCursor = playing && !hud.showMap && !touch;
            var want = lockCursor ? CursorLockMode.Locked : CursorLockMode.None;
            if (Cursor.lockState != want) { Cursor.lockState = want; Cursor.visible = !lockCursor; }
        }

        CarView TakeCar(string type)
        {
            Stack<CarView> s;
            if (carPool.TryGetValue(type, out s) && s.Count > 0) { var v = s.Pop(); v.go.SetActive(true); return v; }
            return new CarView(type, dyn);
        }
        void ReleaseCar(CarView v)
        {
            v.go.SetActive(false);
            Stack<CarView> s; if (!carPool.TryGetValue(v.type, out s)) carPool[v.type] = s = new Stack<CarView>();
            s.Push(v);
        }

        void SyncViews(float dt)
        {
            var P = g.P; var cp = cam.transform.position; float time = Time.unscaledTime;
            if (carsRef != g.cars)
            { // a new world was started: drop every view
                foreach (var kv in carViews) ReleaseCar(kv.Value); carViews.Clear();
                foreach (var kv in pedViews) PoolPed(kv.Value); pedViews.Clear();
                carsRef = g.cars;
            }
            goneCars.Clear();
            foreach (var kv in carViews) if (kv.Key.gone) goneCars.Add(kv.Key);
            foreach (var c in goneCars) { ReleaseCar(carViews[c]); carViews.Remove(c); }
            float carR = lowSpec ? 170 : 260, pedR = lowSpec ? 90 : 150;
            foreach (var c in g.cars)
            {
                CarView v; bool has = carViews.TryGetValue(c, out v);
                var p = Geo.Pos(c.x, c.y); bool vis = (p - cp).sqrMagnitude < carR * carR;
                if (!vis) { if (has) { ReleaseCar(v); carViews.Remove(c); } continue; }
                if (!has) { v = TakeCar(c.type); carViews[c] = v; v.Sync(c, w, 0, time); }
                else v.Sync(c, w, dt, time);
            }
            gonePeds.Clear();
            foreach (var kv in pedViews) if (kv.Key.gone) gonePeds.Add(kv.Key);
            foreach (var q in gonePeds) { PoolPed(pedViews[q]); pedViews.Remove(q); }
            int st = g.Stars;
            foreach (var q in g.peds)
            {
                PedView v; bool has = pedViews.TryGetValue(q, out v);
                var p = Geo.Pos(q.x, q.y); bool vis = (p - cp).sqrMagnitude < pedR * pedR;
                if (!vis) { if (has) { PoolPed(v); pedViews.Remove(q); } continue; }
                bool isNew = !has;
                bool cop = q.kind == PedKind.Cop;
                if (!has) { v = TakePed(PedView.ModelFor(q.id, cop, q.kind == PedKind.Gang)); v.go.SetActive(true); pedViews[q] = v; }
                v.Dress(q.id, q.shirt, q.hair, cop && !q.swat, q.swat);
                bool hostile = (cop && st >= 2) || (q.kind == PedKind.Gang && q.aggro);
                int gun = hostile ? (q.swat ? Game.SMG : Game.PISTOL) : 0;
                v.Sync(q.x, q.y, q.a, q.walk, q.dead, gun, hostile, 0, w, isNew ? 0 : dt);
            }
            bool showP = P.car == null;
            if (playerView.go.activeSelf != showP) playerView.go.SetActive(showP);
            if (showP)
            {
                playerView.Dress(-7, 0xf07a2a, 0x3a2416, false, false, 0x26384f, 0xd9a47c);
                playerView.Sync(P.x, P.y, P.a, P.walk, P.dead, P.cur, P.cool > -1.2f || g.inp.fire, P.punchT, w, dt);
            }
        }
    }
}
