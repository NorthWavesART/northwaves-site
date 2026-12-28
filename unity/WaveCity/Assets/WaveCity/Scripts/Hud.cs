// Wave City - HUD, minimap, menus and on-screen touch controls.
// Built entirely from code with uGUI graphics; clicks are hit-tested by hand so no EventSystem is needed.
using System;
using System.Collections.Generic;
using System.Globalization;
using UnityEngine;
using UnityEngine.UI;
using WaveCity.Sim;

namespace WaveCity
{
    public enum Screen2 { None, Title, Pause, Shop, End }

    public sealed class Hud
    {
        sealed class Btn { public RectTransform rt; public Image bg; public Text label; public Action onClick; public bool enabled = true; }

        public Action onNew, onContinue, onResume, onQuit, onSound, onPauseTap, onCloseShop, onKeepPlaying;
        public bool showMap;
        public Screen2 screen = Screen2.Title;

        readonly Game g; readonly GameInput input; readonly Font font; readonly Canvas canvas; readonly CanvasScaler scaler; readonly RectTransform rootRt;
        readonly Sprite circle, triangle, star;
        readonly Texture2D mapTex;

        // gameplay widgets
        readonly RectTransform play, miniPanel, miniBlips, miniArrow, bigMap, bigBlips, bigArrow, edgeArrow, holdBar, holdFill, stickBase, stickKnob, touchRoot;
        readonly RawImage miniImg, bigImg; readonly Text money, weapon, clock, objective, timer, prompt, note, briefText, bannerText, bannerSub, zone, edgeDist;
        readonly Image[] stars = new Image[5]; readonly Image hpFill, armFill, hurt, briefBox, fade;
        readonly List<Image> blips = new List<Image>(), bigBlipList = new List<Image>();
        readonly TouchButton tFire = new TouchButton(), tAct = new TouchButton(), tHb = new TouchButton(), tWpn = new TouchButton(), tPause = new TouchButton(), tMap = new TouchButton();
        readonly Text tFireL, tActL, tHbL;

        // menus
        readonly RectTransform menu, shop, mapRoot; readonly Text menuTitle, menuSub, menuHelp, shopCash;
        readonly List<Btn> menuBtns = new List<Btn>(), shopBtns = new List<Btn>(); readonly Text[] shopRows = new Text[4]; Btn shopLeave;
        Screen2 built = Screen2.None; bool builtTouch, builtSave, builtSound;
        public bool soundOn = true;

        public Hud(Game g, GameInput input)
        {
            this.g = g; this.input = input;
            font = LoadFont(); circle = MakeSprite(64, Circle); triangle = MakeSprite(64, Triangle); star = MakeSprite(64, Star);
            var go = new GameObject("WaveCityHUD");
            canvas = go.AddComponent<Canvas>(); canvas.renderMode = RenderMode.ScreenSpaceOverlay; canvas.sortingOrder = 100;
            scaler = go.AddComponent<CanvasScaler>(); scaler.uiScaleMode = CanvasScaler.ScaleMode.ScaleWithScreenSize; scaler.referenceResolution = new Vector2(1280, 720);
            scaler.screenMatchMode = CanvasScaler.ScreenMatchMode.MatchWidthOrHeight; scaler.matchWidthOrHeight = 1;
            rootRt = (RectTransform)go.transform;
            mapTex = BuildMapTexture(g.W);

            hurt = Box(rootRt, new Color(.8f, 0, 0, 0)); Stretch(hurt.rectTransform);
            play = Rect(rootRt, "Play"); Stretch(play);

            // minimap (top left)
            miniPanel = Box(play, new Color(0, 0, 0, .55f)).rectTransform; Place(miniPanel, 0, 1, 16, -16, 176, 176);
            var mask = miniPanel.gameObject.AddComponent<RectMask2D>(); mask.enabled = true;
            miniImg = Raw(miniPanel, mapTex); Place(miniImg.rectTransform, .5f, .5f, 0, 0, 170, 170);
            miniBlips = Rect(miniPanel, "Blips"); Place(miniBlips, .5f, .5f, 0, 0, 170, 170);
            miniArrow = Icon(miniPanel, triangle, Color.white).rectTransform; Place(miniArrow, .5f, .5f, 0, 0, 16, 16);
            tMap.rt = miniPanel; input.buttons.Add(tMap);
            zone = Label(play, 18, TextAnchor.UpperLeft, Color.white); Place(zone.rectTransform, 0, 1, 18, -196, 320, 26);
            clock = Label(play, 15, TextAnchor.UpperLeft, new Color(.8f, .85f, .9f)); Place(clock.rectTransform, 0, 1, 18, -218, 200, 22);

            // status (top right)
            money = Label(play, 30, TextAnchor.UpperRight, new Color(.55f, .92f, .6f)); Place(money.rectTransform, 1, 1, -18, -12, 320, 38); money.fontStyle = FontStyle.Bold;
            for (int i = 0; i < 5; i++) { stars[i] = Icon(play, star, Color.white); Place(stars[i].rectTransform, 1, 1, -18 - (4 - i) * 30, -54, 28, 28); }
            var hpBg = Box(play, new Color(0, 0, 0, .55f)); Place(hpBg.rectTransform, 1, 1, -18, -90, 200, 14);
            hpFill = Box(hpBg.rectTransform, new Color(.9f, .28f, .3f)); Bar(hpFill.rectTransform);
            var arBg = Box(play, new Color(0, 0, 0, .55f)); Place(arBg.rectTransform, 1, 1, -18, -108, 200, 8);
            armFill = Box(arBg.rectTransform, new Color(.4f, .7f, 1f)); Bar(armFill.rectTransform);
            weapon = Label(play, 18, TextAnchor.UpperRight, Color.white); Place(weapon.rectTransform, 1, 1, -18, -122, 320, 26);

            // objective (top centre)
            objective = Label(play, 20, TextAnchor.UpperCenter, new Color(1f, .93f, .6f)); Place(objective.rectTransform, .5f, 1, 0, -14, 640, 54);
            timer = Label(play, 30, TextAnchor.UpperCenter, Color.white); Place(timer.rectTransform, .5f, 1, 0, -66, 200, 40); timer.fontStyle = FontStyle.Bold;
            holdBar = Box(play, new Color(0, 0, 0, .6f)).rectTransform; Place(holdBar, .5f, 1, 0, -110, 300, 14);
            holdFill = Box(holdBar, new Color(.95f, .8f, .3f)).rectTransform; Bar(holdFill);

            // messages (bottom centre)
            prompt = Label(play, 22, TextAnchor.MiddleCenter, Color.white); Place(prompt.rectTransform, .5f, 0, 0, 150, 700, 32); prompt.fontStyle = FontStyle.Bold;
            note = Label(play, 20, TextAnchor.MiddleCenter, new Color(.75f, .95f, 1f)); Place(note.rectTransform, .5f, 0, 0, 186, 700, 30);
            briefBox = Box(play, new Color(.04f, .045f, .065f, .84f)); Place(briefBox.rectTransform, .5f, 0, 0, 24, 700, 104);
            briefText = Label(briefBox.rectTransform, 17, TextAnchor.MiddleCenter, Color.white); Stretch(briefText.rectTransform, 14);
            bannerText = Label(play, 64, TextAnchor.MiddleCenter, Color.white); Place(bannerText.rectTransform, .5f, .5f, 0, 110, 1200, 84); bannerText.fontStyle = FontStyle.Bold;
            bannerSub = Label(play, 26, TextAnchor.MiddleCenter, Color.white); Place(bannerSub.rectTransform, .5f, .5f, 0, 58, 1000, 36);

            edgeArrow = Icon(play, triangle, new Color(1f, .85f, .3f)).rectTransform; Place(edgeArrow, .5f, .5f, 0, 0, 26, 26);
            edgeDist = Label(edgeArrow, 14, TextAnchor.MiddleCenter, Color.white); Place(edgeDist.rectTransform, .5f, .5f, 0, -26, 90, 20);

            // touch controls
            touchRoot = Rect(play, "Touch"); Stretch(touchRoot);
            stickBase = Icon(touchRoot, circle, new Color(1, 1, 1, .14f)).rectTransform; stickBase.sizeDelta = new Vector2(150, 150); stickBase.anchorMin = stickBase.anchorMax = Vector2.zero;
            stickKnob = Icon(touchRoot, circle, new Color(1, 1, 1, .4f)).rectTransform; stickKnob.sizeDelta = new Vector2(64, 64); stickKnob.anchorMin = stickKnob.anchorMax = Vector2.zero;
            tFireL = TouchBtn(tFire, 1, 0, -110, 110, 130, "FIRE", new Color(.9f, .3f, .3f, .5f));
            tHbL = TouchBtn(tHb, 1, 0, -250, 70, 100, "BRAKE", new Color(1, 1, 1, .28f));
            tActL = TouchBtn(tAct, 1, 0, -90, 250, 100, "ENTER", new Color(.3f, .7f, 1f, .5f));
            TouchBtn(tWpn, 1, 0, -220, 200, 80, "WPN", new Color(1, 1, 1, .28f));
            TouchBtn(tPause, 1, 1, -250, -40, 56, "II", new Color(1, 1, 1, .28f));

            // full map
            mapRoot = Box(rootRt, new Color(0, 0, 0, .78f)).rectTransform; Stretch(mapRoot);
            bigMap = Rect(mapRoot, "Map"); Place(bigMap, .5f, .5f, 0, 0, 620, 620);
            bigImg = Raw(bigMap, mapTex); Stretch(bigImg.rectTransform);
            bigBlips = Rect(bigMap, "Blips"); Stretch(bigBlips);
            bigArrow = Icon(bigMap, triangle, Color.white).rectTransform; bigArrow.sizeDelta = new Vector2(20, 20); bigArrow.anchorMin = bigArrow.anchorMax = Vector2.zero;
            var mapHelp = Label(mapRoot, 16, TextAnchor.LowerCenter, new Color(.85f, .85f, .85f)); Place(mapHelp.rectTransform, .5f, 0, 0, 10, 1000, 24);
            mapHelp.text = "Yellow: job   H: safehouse   +: hospital   A: guns   S: spray shop   P: police   -   M / tap to close";

            fade = Box(rootRt, new Color(0, 0, 0, 0)); Stretch(fade.rectTransform);

            // menus
            menu = Box(rootRt, new Color(.04f, .05f, .08f, .9f)).rectTransform; Place(menu, .5f, .5f, 0, 0, 560, 600);
            menuTitle = Label(menu, 60, TextAnchor.UpperCenter, new Color(.24f, .77f, .75f)); Place(menuTitle.rectTransform, .5f, 1, 0, -22, 540, 76); menuTitle.fontStyle = FontStyle.Bold;
            menuSub = Label(menu, 17, TextAnchor.UpperCenter, new Color(.8f, .84f, .9f)); Place(menuSub.rectTransform, .5f, 1, 0, -100, 500, 60);
            menuHelp = Label(menu, 14, TextAnchor.LowerCenter, new Color(.66f, .7f, .78f)); Place(menuHelp.rectTransform, .5f, 0, 0, 16, 520, 150);

            shop = Box(rootRt, new Color(.04f, .05f, .08f, .94f)).rectTransform; Place(shop, .5f, .5f, 0, 0, 520, 440);
            var st = Label(shop, 30, TextAnchor.UpperLeft, Color.white); Place(st.rectTransform, 0, 1, 22, -16, 300, 40); st.text = "Riptide Arms"; st.fontStyle = FontStyle.Bold;
            shopLeave = MakeBtn(shop, "Leave", () => { if (onCloseShop != null) onCloseShop(); }); Place(shopLeave.rt, 1, 1, -18, -16, 120, 40);
            shopCash = Label(shop, 18, TextAnchor.UpperLeft, new Color(.55f, .92f, .6f)); Place(shopCash.rectTransform, 0, 1, 22, -62, 300, 26);
            for (int i = 0; i < 4; i++)
            {
                int idx = i;
                shopRows[i] = Label(shop, 18, TextAnchor.MiddleLeft, Color.white); Place(shopRows[i].rectTransform, 0, 1, 22, -104 - i * 78, 330, 64);
                var b = MakeBtn(shop, "$", () => g.Buy(idx)); Place(b.rt, 1, 1, -18, -110 - i * 78, 120, 52); shopBtns.Add(b);
            }
        }

        // ------------------------------------------------------------------ builders
        static Font LoadFont()
        {
            Font f = null;
            try { f = Resources.GetBuiltinResource<Font>("LegacyRuntime.ttf"); } catch (Exception) { }
            if (f == null) try { f = Resources.GetBuiltinResource<Font>("Arial.ttf"); } catch (Exception) { }
            if (f == null) f = Font.CreateDynamicFontFromOSFont("Arial", 16);
            return f;
        }

        static RectTransform Rect(Transform parent, string name)
        {
            var go = new GameObject(name, typeof(RectTransform)); go.transform.SetParent(parent, false); return (RectTransform)go.transform;
        }
        static Image Box(Transform parent, Color c) { var r = Rect(parent, "Box"); var i = r.gameObject.AddComponent<Image>(); i.color = c; i.raycastTarget = false; return i; }
        static Image Icon(Transform parent, Sprite s, Color c) { var i = Box(parent, c); i.sprite = s; return i; }
        static RawImage Raw(Transform parent, Texture t) { var r = Rect(parent, "Raw"); var i = r.gameObject.AddComponent<RawImage>(); i.texture = t; i.raycastTarget = false; return i; }
        Text Label(Transform parent, int size, TextAnchor a, Color c)
        {
            var r = Rect(parent, "Text"); var t = r.gameObject.AddComponent<Text>();
            t.font = font; t.fontSize = size; t.alignment = a; t.color = c; t.raycastTarget = false; t.supportRichText = false;
            t.horizontalOverflow = HorizontalWrapMode.Wrap; t.verticalOverflow = VerticalWrapMode.Overflow;
            var sh = r.gameObject.AddComponent<Shadow>(); sh.effectColor = new Color(0, 0, 0, .8f); sh.effectDistance = new Vector2(1.5f, -1.5f);
            return t;
        }
        /// <summary>Anchor + pivot at (ax, ay), offset (x, y), size (w, h).</summary>
        static void Place(RectTransform r, float ax, float ay, float x, float y, float w, float h)
        {
            r.anchorMin = r.anchorMax = r.pivot = new Vector2(ax, ay); r.anchoredPosition = new Vector2(x, y); r.sizeDelta = new Vector2(w, h);
        }
        static void Stretch(RectTransform r, float pad = 0) { r.anchorMin = Vector2.zero; r.anchorMax = Vector2.one; r.offsetMin = new Vector2(pad, pad); r.offsetMax = new Vector2(-pad, -pad); }
        static void Bar(RectTransform r) { r.anchorMin = Vector2.zero; r.anchorMax = Vector2.one; r.pivot = new Vector2(0, .5f); r.offsetMin = new Vector2(2, 2); r.offsetMax = new Vector2(-2, -2); }
        static void Fill(RectTransform r, float k) { r.anchorMax = new Vector2(Mathf.Clamp01(k), 1); }

        Btn MakeBtn(Transform parent, string text, Action onClick)
        {
            var b = new Btn { onClick = onClick };
            b.bg = Box(parent, new Color(.16f, .5f, .52f, 1)); b.rt = b.bg.rectTransform;
            b.label = Label(b.rt, 20, TextAnchor.MiddleCenter, Color.white); Stretch(b.label.rectTransform); b.label.text = text; b.label.fontStyle = FontStyle.Bold;
            return b;
        }

        Text TouchBtn(TouchButton tb, float ax, float ay, float x, float y, float size, string text, Color c)
        {
            var img = Icon(touchRoot, circle, c); Place(img.rectTransform, ax, ay, x, y, size, size); img.rectTransform.pivot = new Vector2(.5f, .5f);
            var l = Label(img.rectTransform, Mathf.RoundToInt(size * .2f), TextAnchor.MiddleCenter, Color.white); Stretch(l.rectTransform); l.text = text; l.fontStyle = FontStyle.Bold;
            tb.rt = img.rectTransform; input.buttons.Add(tb); return l;
        }

        static Sprite MakeSprite(int n, Func<float, float, float> shape)
        {
            var t = new Texture2D(n, n, TextureFormat.RGBA32, false) { wrapMode = TextureWrapMode.Clamp };
            var px = new Color32[n * n];
            for (int y = 0; y < n; y++) for (int x = 0; x < n; x++)
            {
                float a = Mathf.Clamp01(shape((x + .5f) / n * 2 - 1, (y + .5f) / n * 2 - 1) * n * .5f + .5f);
                px[y * n + x] = new Color32(255, 255, 255, (byte)(a * 255));
            }
            t.SetPixels32(px); t.Apply();
            return Sprite.Create(t, new Rect(0, 0, n, n), new Vector2(.5f, .5f), 100);
        }
        // signed-distance-like shapes: > 0 inside
        static float Circle(float x, float y) { return .94f - Mathf.Sqrt(x * x + y * y); }
        static float Triangle(float x, float y) { return Mathf.Min(y + .8f, Mathf.Min((.9f - y) * .45f - x, (.9f - y) * .45f + x)); }
        static float Star(float x, float y)
        {
            float a = Mathf.Atan2(x, y), r = Mathf.Sqrt(x * x + y * y), seg = Mathf.PI * 2 / 5, k = Mathf.Abs(((a % seg) + seg) % seg - seg / 2) / (seg / 2);
            return Mathf.Lerp(.95f, .42f, 1 - k) - r;
        }

        static Texture2D BuildMapTexture(World w)
        {
            var t = new Texture2D(w.MW, w.MH, TextureFormat.RGBA32, false) { filterMode = FilterMode.Point, wrapMode = TextureWrapMode.Clamp };
            var cols = new[] { new Color32(38, 84, 124, 255), new Color32(196, 178, 128, 255), new Color32(74, 118, 58, 255), new Color32(58, 60, 66, 255), new Color32(150, 150, 146, 255),
                               new Color32(104, 96, 90, 255), new Color32(82, 138, 66, 255), new Color32(92, 94, 98, 255), new Color32(170, 160, 146, 255) };
            var px = new Color32[w.MW * w.MH];
            for (int y = 0; y < w.MH; y++) for (int x = 0; x < w.MW; x++) px[(w.MH - 1 - y) * w.MW + x] = cols[Mathf.Min(8, w.TileAt(x, y))];
            t.SetPixels32(px); t.Apply(); return t;
        }

        // ------------------------------------------------------------------ menus
        void BuildMenu()
        {
            foreach (var b in menuBtns) UnityEngine.Object.Destroy(b.rt.gameObject);
            menuBtns.Clear();
            bool touch = input.touchMode;
            if (screen == Screen2.Title)
            {
                menuTitle.text = "WAVE CITY"; menuSub.text = "An open-world crime story. Eight jobs, one city, one big wave.";
                if (g.HasSave()) AddMenu("Continue", onContinue);
                AddMenu("New game", onNew);
                AddMenu("Sound: " + (soundOn ? "on" : "off"), onSound);
                menuHelp.text = touch
                    ? "Left side: move / steer    Right side: look\nFIRE / GAS    BRAKE (then reverse)    ENTER / EXIT    WPN\nTap the minimap for the map"
                    : "WASD move / drive    Mouse look    Left click fire    E enter / exit / use\nSpace handbrake    Shift sprint    Q or wheel: weapons    M map    Esc pause    N mute\nGamepad: sticks, RT gas / fire, LT brake, Y enter, A handbrake";
            }
            else if (screen == Screen2.Pause)
            {
                menuTitle.text = "PAUSED"; menuSub.text = "The game saves at the safehouse (H on the map).";
                AddMenu("Resume", onResume); AddMenu("Sound: " + (soundOn ? "on" : "off"), onSound); AddMenu("Quit to title", onQuit);
                menuHelp.text = "";
            }
            else if (screen == Screen2.End)
            {
                menuTitle.text = "THE BIG WAVE";
                menuSub.text = "You cracked the vault and the city is yours.\nCash: $" + g.money.ToString("N0", CultureInfo.InvariantCulture) + "   Wave tokens: " + g.tokens.Count + "/20";
                AddMenu("Keep playing", onKeepPlaying); AddMenu("Quit to title", onQuit);
                menuHelp.text = "Thanks for playing.";
            }
            for (int i = 0; i < menuBtns.Count; i++) Place(menuBtns[i].rt, .5f, 1, 0, -190 - i * 70, 320, 56);
            built = screen; builtTouch = touch; builtSave = g.HasSave(); builtSound = soundOn;
        }
        void AddMenu(string text, Action a) { menuBtns.Add(MakeBtn(menu, text, () => { if (a != null) a(); })); }

        void Click(List<Btn> list)
        {
            if (input.confirmDown && list.Count > 0 && list[0].enabled) { list[0].onClick(); return; }
            if (!input.clickDown) return;
            foreach (var b in list)
                if (b.enabled && RectTransformUtility.RectangleContainsScreenPoint(b.rt, input.pointer, null)) { b.onClick(); return; }
        }

        // ------------------------------------------------------------------ per frame
        Image Blip(List<Image> pool, RectTransform parent, int i)
        {
            while (pool.Count <= i) { var b = Icon(parent, circle, Color.white); b.rectTransform.anchorMin = b.rectTransform.anchorMax = new Vector2(.5f, .5f); pool.Add(b); }
            pool[i].gameObject.SetActive(true); return pool[i];
        }

        public void Sync(float camYaw, float dt)
        {
            var P = g.P; var W = g.W;
            scaler.matchWidthOrHeight = Screen.width < Screen.height ? 0 : 1;
            input.uiScale = canvas.scaleFactor;
            bool inPlay = g.mode != "title", menuOn = screen == Screen2.Title || screen == Screen2.Pause || screen == Screen2.End;
            play.gameObject.SetActive(inPlay);
            menu.gameObject.SetActive(menuOn); shop.gameObject.SetActive(screen == Screen2.Shop);
            mapRoot.gameObject.SetActive(showMap && inPlay && screen == Screen2.None);
            input.playing = inPlay && screen == Screen2.None && !showMap;

            if (menuOn)
            {
                if (built != screen || builtTouch != input.touchMode || builtSave != g.HasSave() || builtSound != soundOn) BuildMenu();
                Click(menuBtns);
            }
            else built = Screen2.None;
            if (screen == Screen2.Shop)
            {
                shopCash.text = "Cash: $" + g.money.ToString("N0", CultureInfo.InvariantCulture);
                for (int i = 0; i < 4; i++)
                {
                    var it = Game.GUN_ITEMS[i]; bool owned = it.weapon >= 0 && P.own[it.weapon];
                    shopRows[i].text = it.label + (owned ? " ammo" : "") + "\n" + it.sub + "  -  have " + (it.weapon >= 0 ? P.ammo[it.weapon] : Mathf.RoundToInt(P.armor));
                    shopBtns[i].label.text = "$" + g.ItemPrice(i); shopBtns[i].enabled = g.CanBuy(i);
                    shopBtns[i].bg.color = shopBtns[i].enabled ? new Color(.16f, .5f, .52f, 1) : new Color(.25f, .27f, .3f, 1);
                }
                if (input.clickDown && RectTransformUtility.RectangleContainsScreenPoint(shopLeave.rt, input.pointer, null)) shopLeave.onClick();
                else Click(shopBtns);
            }
            if (!inPlay) return;

            // status
            money.text = "$" + g.money.ToString("N0", CultureInfo.InvariantCulture);
            int st = g.Stars; bool flash = st > 0 && g.evadeT > 3 && ((int)(g.t * 4) & 1) == 0;
            for (int i = 0; i < 5; i++) stars[i].color = i < st ? (flash ? new Color(1, 1, 1, .5f) : new Color(1f, .82f, .2f)) : new Color(1, 1, 1, .16f);
            Fill(hpFill.rectTransform, P.hp / P.maxHp); Fill(armFill.rectTransform, P.armor / 100f);
            var wp = Game.WEAP[P.cur]; weapon.text = P.car != null ? P.car.spec.name + (P.car.hp < 40 ? "  (damaged)" : "") : wp.name + (P.cur > 0 ? "  " + P.ammo[P.cur] : "");
            int hh = (int)(g.clock / 60) % 24, mm = (int)g.clock % 60; clock.text = hh.ToString("00") + ":" + mm.ToString("00");
            zone.text = g.zone; var zc = zone.color; zc.a = g.zoneT > 0 ? 1 : .55f; zone.color = zc;

            // objective
            var step = g.CurrentStep; var m = g.mission;
            objective.text = step != null ? step.Text : g.story < g.MISSIONS.Count ? (g.Stars > 0 ? "Lose the cops to take the next job" : "Next job: follow the yellow marker") : "Wave City is yours. Roam free.";
            timer.gameObject.SetActive(m != null && m.hasTimer);
            if (m != null && m.hasTimer) { int s = Mathf.Max(0, Mathf.CeilToInt(m.timer)); timer.text = (s / 60) + ":" + (s % 60).ToString("00"); timer.color = s <= 10 ? new Color(1f, .35f, .35f) : Color.white; }
            bool hold = step != null && step.t == StepT.Hold; holdBar.gameObject.SetActive(hold);
            if (hold) Fill(holdFill, step.prog / step.secs);

            // messages
            prompt.text = g.prompt;
            note.text = g.note != null ? g.note.text : "";
            briefBox.gameObject.SetActive(g.brief != null);
            if (g.brief != null) { briefText.text = g.brief.text; var bc = briefBox.color; bc.a = .84f * Mathf.Clamp01(g.brief.t * 2); briefBox.color = bc; }
            bool ban = g.banner != null; bannerText.gameObject.SetActive(ban); bannerSub.gameObject.SetActive(ban);
            if (ban)
            {
                float a = Mathf.Clamp01(Mathf.Min(g.banner.t * 4, (4 - g.banner.t) * 2)); var c = Geo.Col(g.banner.col, a);
                bannerText.text = g.banner.text; bannerText.color = c; bannerSub.text = g.banner.sub; bannerSub.color = new Color(1, 1, 1, a);
            }
            var hc = hurt.color; hc.a = Mathf.Clamp01(P.hurtT / .35f) * .35f; hurt.color = hc;
            var fc = fade.color; fc.a = g.mode == "dead" ? Mathf.Clamp01((g.deadT - 2.2f) / 1.1f) : Mathf.MoveTowards(fc.a, 0, dt * 2); fade.color = fc;

            // minimap
            float span = 1400f, mapW = W.MW * World.T, mapH = W.MH * World.T, uw = span / mapW, uh = span / mapH;
            miniImg.uvRect = new Rect(P.x / mapW - uw / 2, 1 - P.y / mapH - uh / 2, uw, uh);
            miniArrow.localRotation = Quaternion.Euler(0, 0, -(P.a * Mathf.Rad2Deg) - 90);
            foreach (var b in blips) b.gameObject.SetActive(false);
            foreach (var b in bigBlipList) b.gameObject.SetActive(false);
            int nb = 0, nB = 0; float half = 85f, big = bigMap.sizeDelta.x;
            Action<float, float, Color, float, bool> blip = (x, y, col, size, clampEdge) =>
            {
                float bx = (x - P.x) / span * 170f, by = -(y - P.y) / span * 170f; bool outside = Mathf.Abs(bx) > half - 5 || Mathf.Abs(by) > half - 5;
                if (!outside || clampEdge)
                {
                    var bi = Blip(blips, miniBlips, nb++); bi.color = col; bi.rectTransform.sizeDelta = new Vector2(size, size) * (outside ? .8f : 1);
                    bi.rectTransform.anchoredPosition = new Vector2(Mathf.Clamp(bx, -half + 5, half - 5), Mathf.Clamp(by, -half + 5, half - 5));
                }
                if (showMap)
                {
                    var bb = Blip(bigBlipList, bigBlips, nB++); bb.color = col; bb.rectTransform.sizeDelta = new Vector2(size, size) * 1.4f;
                    bb.rectTransform.anchoredPosition = new Vector2((x / mapW - .5f) * big, (.5f - y / mapH) * big);
                }
            };
            foreach (var s in g.shops) blip(s.pos.x, s.pos.y, Geo.Col(s.col), 9, false);
            foreach (var c in g.cars) if (c.driver == Driver.Cop && !c.dead) blip(c.x, c.y, ((int)(g.t * 4) & 1) == 0 ? new Color(1f, .3f, .3f) : new Color(.35f, .55f, 1f), 8, false);
            var tg = g.MissionTargets(); Target bestT = default(Target); float bd = 1e18f;
            foreach (var t in tg)
            {
                blip(t.x, t.y, t.start ? new Color(1f, .82f, .2f) : new Color(.24f, .9f, .86f), 12, true);
                float d = Game.Hyp(t.x - P.x, t.y - P.y); if (d < bd) { bd = d; bestT = t; }
            }
            if (showMap)
            {
                bigArrow.anchoredPosition = new Vector2(P.x / mapW * big, (1 - P.y / mapH) * big);
                bigArrow.localRotation = miniArrow.localRotation;
                if (input.clickDown || input.pauseDown) showMap = false;
            }

            // pointer towards the objective
            bool edge = tg.Count > 0 && bd > 420 && screen == Screen2.None && !showMap;
            edgeArrow.gameObject.SetActive(edge);
            if (edge)
            {
                float a = Game.Wrap(Mathf.Atan2(bestT.y - P.y, bestT.x - P.x) - camYaw), R = 250;
                edgeArrow.anchoredPosition = new Vector2(Mathf.Sin(a) * R * 1.5f, Mathf.Cos(a) * R);
                edgeArrow.localRotation = Quaternion.Euler(0, 0, -a * Mathf.Rad2Deg);
                edgeDist.rectTransform.rotation = Quaternion.identity; edgeDist.text = Mathf.RoundToInt(bd * Geo.S) + " m";
            }

            // touch controls
            bool touch = input.touchMode && screen == Screen2.None && g.mode == "play";
            touchRoot.gameObject.SetActive(touch);
            if (touch)
            {
                bool car = P.car != null;
                tFireL.text = car ? "GAS" : "FIRE"; tHbL.text = car ? "BRAKE" : "RUN"; tActL.text = car ? "EXIT" : "ENTER";
                stickBase.gameObject.SetActive(input.stickOn); stickKnob.gameObject.SetActive(input.stickOn);
                if (input.stickOn)
                {
                    float k = 1f / canvas.scaleFactor; var o = input.stickOrigin * k; var d = Vector2.ClampMagnitude((input.stickPos - input.stickOrigin) * k, 70);
                    stickBase.anchoredPosition = o; stickKnob.anchoredPosition = o + d;
                }
                if (tPause.down && onPauseTap != null) onPauseTap();
                if (tMap.down) showMap = true;
            }
        }

        // touch button state for the game loop
        public bool TouchFire { get { return tFire.held; } }
        public bool TouchBrake { get { return tHb.held; } }
        public bool TouchActDown { get { return tAct.down; } }
        public bool TouchWpnDown { get { return tWpn.down; } }
    }
}
