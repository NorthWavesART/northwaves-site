// Wave City - input from keyboard + mouse, gamepad and touch.
// Works with the Input System package (preferred) and with the legacy Input Manager.
using System.Collections.Generic;
using UnityEngine;
#if ENABLE_INPUT_SYSTEM
using UnityEngine.InputSystem;
#endif

namespace WaveCity
{
    public sealed class TouchButton
    {
        public RectTransform rt; public bool held, down; public int finger = -1;
    }

    public sealed class GameInput
    {
        public struct Pt { public int id; public Vector2 pos; public bool began, ended; }
        public readonly List<Pt> touches = new List<Pt>();
        public readonly List<TouchButton> buttons = new List<TouchButton>();

        public bool touchMode, gamepad;
        public Vector2 move, look, pointer;
        public bool fire, sprint, handbrake, gas, brake;
        public bool actionDown, pauseDown, mapDown, muteDown, weaponNext, weaponPrev, clickDown, confirmDown;
        public int weaponSlot = -1;

        // touch stick / look state
        public bool stickOn; public Vector2 stickOrigin, stickPos;
        int stickId = -1, lookId = -1; Vector2 lookLast;
        public float uiScale = 1;          // canvas scale factor, set by the HUD
        public bool playing;               // gameplay touch zones are active

        public GameInput() { touchMode = Application.isMobilePlatform; }

        public void Poll()
        {
            move = Vector2.zero; look = Vector2.zero; fire = sprint = handbrake = gas = brake = false;
            actionDown = pauseDown = mapDown = muteDown = weaponNext = weaponPrev = clickDown = confirmDown = false; weaponSlot = -1;
            touches.Clear(); gamepad = false;
            float kx = 0, ky = 0;
#if ENABLE_INPUT_SYSTEM
            var kb = Keyboard.current; var ms = Mouse.current; var gp = Gamepad.current; var ts = Touchscreen.current;
            if (kb != null)
            {
                kx = (kb.dKey.isPressed || kb.rightArrowKey.isPressed ? 1 : 0) - (kb.aKey.isPressed || kb.leftArrowKey.isPressed ? 1 : 0);
                ky = (kb.wKey.isPressed || kb.upArrowKey.isPressed ? 1 : 0) - (kb.sKey.isPressed || kb.downArrowKey.isPressed ? 1 : 0);
                sprint = kb.leftShiftKey.isPressed || kb.rightShiftKey.isPressed; handbrake = kb.spaceKey.isPressed;
                actionDown = kb.eKey.wasPressedThisFrame || kb.fKey.wasPressedThisFrame;
                pauseDown = kb.escapeKey.wasPressedThisFrame || kb.pKey.wasPressedThisFrame;
                mapDown = kb.mKey.wasPressedThisFrame; muteDown = kb.nKey.wasPressedThisFrame; weaponNext = kb.qKey.wasPressedThisFrame;
                confirmDown = kb.enterKey.wasPressedThisFrame;
                if (kb.digit1Key.wasPressedThisFrame) weaponSlot = 0; if (kb.digit2Key.wasPressedThisFrame) weaponSlot = 1;
                if (kb.digit3Key.wasPressedThisFrame) weaponSlot = 2; if (kb.digit4Key.wasPressedThisFrame) weaponSlot = 3;
            }
            if (ms != null)
            {
                look += ms.delta.ReadValue(); fire |= ms.leftButton.isPressed; clickDown |= ms.leftButton.wasPressedThisFrame; pointer = ms.position.ReadValue();
                float sc = ms.scroll.ReadValue().y; if (sc > 0) weaponNext = true; else if (sc < 0) weaponPrev = true;
            }
            if (gp != null)
            {
                var ls = gp.leftStick.ReadValue(); var rs = gp.rightStick.ReadValue();
                float rt = gp.rightTrigger.ReadValue(), lt = gp.leftTrigger.ReadValue();
                if (ls.magnitude > .15f || rs.magnitude > .15f || rt > .1f || lt > .1f) gamepad = true;
                if (ls.magnitude > .15f) { kx += ls.x; ky += ls.y; }
                if (rs.magnitude > .15f) look += new Vector2(rs.x, rs.y) * 900f * Time.unscaledDeltaTime;
                if (rt > .3f) { fire = true; gas = true; }
                if (lt > .3f) brake = true;
                handbrake |= gp.buttonSouth.isPressed; sprint |= gp.leftStickButton.isPressed;
                actionDown |= gp.buttonNorth.wasPressedThisFrame; pauseDown |= gp.startButton.wasPressedThisFrame; mapDown |= gp.selectButton.wasPressedThisFrame;
                weaponNext |= gp.rightShoulder.wasPressedThisFrame; weaponPrev |= gp.leftShoulder.wasPressedThisFrame; confirmDown |= gp.buttonSouth.wasPressedThisFrame;
            }
            if (ts != null)
                foreach (var t in ts.touches)
                {
                    var ph = t.phase.ReadValue();
                    if (ph == UnityEngine.InputSystem.TouchPhase.None) continue;
                    touches.Add(new Pt { id = t.touchId.ReadValue(), pos = t.position.ReadValue(), began = ph == UnityEngine.InputSystem.TouchPhase.Began, ended = ph == UnityEngine.InputSystem.TouchPhase.Ended || ph == UnityEngine.InputSystem.TouchPhase.Canceled });
                }
#else
            kx = (Input.GetKey(KeyCode.D) || Input.GetKey(KeyCode.RightArrow) ? 1 : 0) - (Input.GetKey(KeyCode.A) || Input.GetKey(KeyCode.LeftArrow) ? 1 : 0);
            ky = (Input.GetKey(KeyCode.W) || Input.GetKey(KeyCode.UpArrow) ? 1 : 0) - (Input.GetKey(KeyCode.S) || Input.GetKey(KeyCode.DownArrow) ? 1 : 0);
            sprint = Input.GetKey(KeyCode.LeftShift) || Input.GetKey(KeyCode.RightShift); handbrake = Input.GetKey(KeyCode.Space);
            actionDown = Input.GetKeyDown(KeyCode.E) || Input.GetKeyDown(KeyCode.F);
            pauseDown = Input.GetKeyDown(KeyCode.Escape) || Input.GetKeyDown(KeyCode.P);
            mapDown = Input.GetKeyDown(KeyCode.M); muteDown = Input.GetKeyDown(KeyCode.N); weaponNext = Input.GetKeyDown(KeyCode.Q);
            confirmDown = Input.GetKeyDown(KeyCode.Return);
            for (int i = 0; i < 4; i++) if (Input.GetKeyDown(KeyCode.Alpha1 + i)) weaponSlot = i;
            if (Input.touchCount == 0)
            {
                look += new Vector2(Input.GetAxisRaw("Mouse X"), Input.GetAxisRaw("Mouse Y")) * 10f;
                fire |= Input.GetMouseButton(0); clickDown |= Input.GetMouseButtonDown(0); pointer = Input.mousePosition;
                float sc = Input.mouseScrollDelta.y; if (sc > 0) weaponNext = true; else if (sc < 0) weaponPrev = true;
            }
            for (int i = 0; i < Input.touchCount; i++)
            {
                var t = Input.GetTouch(i);
                touches.Add(new Pt { id = t.fingerId, pos = t.position, began = t.phase == UnityEngine.TouchPhase.Began, ended = t.phase == UnityEngine.TouchPhase.Ended || t.phase == UnityEngine.TouchPhase.Canceled });
            }
#endif
            move = new Vector2(Mathf.Clamp(kx, -1, 1), Mathf.Clamp(ky, -1, 1));
            if (touches.Count > 0) { touchMode = true; fire = false; look = Vector2.zero; clickDown = false; }
            else if (kx != 0 || ky != 0 || clickDown) { if (!Application.isMobilePlatform) touchMode = false; }
            if (touchMode) PollTouch();
        }

        void PollTouch()
        {
            foreach (var b in buttons) b.down = false;
            bool stickSeen = false, lookSeen = false;
            foreach (var t in touches)
            {
                if (t.began) { clickDown = true; pointer = t.pos; }
                TouchButton owner = null;
                foreach (var b in buttons) if (b.finger == t.id) owner = b;
                if (owner == null && t.began)
                    foreach (var b in buttons)
                        if (b.rt != null && b.rt.gameObject.activeInHierarchy && RectTransformUtility.RectangleContainsScreenPoint(b.rt, t.pos, null)) { owner = b; b.finger = t.id; b.down = true; break; }
                if (owner != null) { owner.held = !t.ended; if (t.ended) owner.finger = -1; continue; }
                if (!playing) continue;
                if (t.id == stickId || (stickId < 0 && t.began && t.pos.x < Screen.width * .45f))
                {
                    if (stickId < 0) { stickId = t.id; stickOrigin = t.pos; }
                    stickPos = t.pos; stickSeen = !t.ended;
                    if (t.ended) stickId = -1;
                }
                else if (t.id == lookId || (lookId < 0 && t.began))
                {
                    if (lookId < 0) { lookId = t.id; lookLast = t.pos; }
                    look += (t.pos - lookLast) * 1.6f; lookLast = t.pos; lookSeen = !t.ended;
                    if (t.ended) lookId = -1;
                }
            }
            foreach (var b in buttons) if (b.finger >= 0 && !HasTouch(b.finger)) { b.finger = -1; b.held = false; }
            if (!stickSeen && stickId >= 0 && !HasTouch(stickId)) stickId = -1;
            if (!lookSeen && lookId >= 0 && !HasTouch(lookId)) lookId = -1;
            stickOn = stickId >= 0;
            if (stickOn)
            {
                var d = (stickPos - stickOrigin) / (70f * Mathf.Max(.5f, uiScale));
                if (d.magnitude > 1) d.Normalize();
                if (d.magnitude < .12f) d = Vector2.zero;
                move = d;
            }
        }

        bool HasTouch(int id) { foreach (var t in touches) if (t.id == id && !t.ended) return true; return false; }
    }
}
