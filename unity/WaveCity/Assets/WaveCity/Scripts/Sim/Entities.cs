// Wave City - simulation data types. No UnityEngine dependency.
using System;
using System.Collections.Generic;

namespace WaveCity.Sim
{
    public sealed class Spec
    {
        public string key, name; public float L, W, max, acc, turn, mass;
        public Spec(string key, string name, float L, float W, float max, float acc, float turn, float mass)
        { this.key = key; this.name = name; this.L = L; this.W = W; this.max = max; this.acc = acc; this.turn = turn; this.mass = mass; }
    }

    public sealed class Weap
    {
        public string key, name; public float rate, range, dmg, carDmg, spread; public int pellets;
        public Weap(string key, string name, float rate, float range, float dmg, float carDmg, float spread, int pellets)
        { this.key = key; this.name = name; this.rate = rate; this.range = range; this.dmg = dmg; this.carDmg = carDmg; this.spread = spread; this.pellets = pellets; }
    }

    public enum Driver { None, AI, Cop, Player }
    public enum PedKind { Civ, Cop, Gang, Fare }

    public sealed class CarInp { public float thr, brake, steer; public bool hb; }
    public struct Wp { public float x, y; public char k; public int d; }

    public sealed class AI
    {
        public int ni, nj, d; public bool hasNode;
        public readonly List<Wp> wp = new List<Wp>();
        public bool turn; public float cruise, stuckT, revT, waitT, pushT, panic;
    }

    public sealed class Car
    {
        public int id; public float x, y, a, vx, vy; public string type; public Spec spec;
        public float hp = 100; public Driver driver; public AI ai; public readonly CarInp inp = new CarInp();
        public float burnT, deadT, smoke; public bool dead, m, parked, gone, byPlayer; public int color;
        public float Speed { get { return MathF.Sqrt(vx * vx + vy * vy); } }
    }

    public sealed class Ped
    {
        public int id; public PedKind kind; public bool swat;
        public float x, y, a, r = 7, hp, speed, deadT; public bool dead, gone, m;
        public bool hasTgt; public float tgx, tgy; public int dir;
        public float stuck, fleeT, fa, cool, sideT, sideA, walk, kx, ky; public bool aggro;
        public int shirt, hair;
    }

    public sealed class Pickup
    {
        public string kind; public float x, y; public int idx, amt; public float hideT, life; public bool hasLife, isFixed, gone;
    }

    public sealed class Part { public float x, y, vx, vy, life, max, size; public int col; public char type; }
    public struct Tracer { public float x1, y1, x2, y2, life; }
    public struct SfxEvent { public string type; public float vol; }

    public sealed class Player
    {
        public float x, y, a, r = 8, hp = 100, maxHp = 100, armor;
        public Car car; public readonly bool[] own = new bool[4]; public readonly int[] ammo = new int[4];
        public int cur; public float cool, bustT, walk, hurtT, punchT; public bool dead;
    }

    public sealed class Shop { public string k, name, label; public V2 pos; public int col; }
    public sealed class GunItem { public int weapon; public string label, sub; public int price, ammo, refill; }

    public sealed class Banner { public string text, sub; public int col; public float t; }
    public sealed class Timed { public string text; public float t; }

    public enum StepT { Car, Goto, Hold, Kill, Destroy, Lose }

    public sealed class Step
    {
        public StepT t; public string text; public Func<string> textFn;
        public bool hasPos; public V2 pos; public float r; public bool car, foot, stop;
        public bool hasTime; public float time, secs, prog;
        public Func<string> failIf; public Action done, start;
        public List<Ped> pedTargets; public List<Car> carTargets;
        public bool hasNext; public V2 next;
        public string Text { get { return textFn != null ? textFn() : text; } }
    }

    public sealed class Mission
    {
        public MissionDef def; public int idx, si = -1; public List<Step> steps;
        public bool hasTimer; public float timer;
        public readonly List<Car> cars = new List<Car>(); public readonly List<Ped> peds = new List<Ped>();
    }

    public sealed class MissionDef
    {
        public string name, who, at, intro; public int reward; public Func<Mission, List<Step>> build;
    }

    public struct Target { public float x, y; public bool start; }

    /// <summary>Per-frame player input, filled in by the Unity layer.</summary>
    public sealed class InputState
    {
        public float moveX, moveY;      // moveY > 0 = forward / throttle
        public bool sprint, handbrake, fire;
        public bool gas, brake;         // on-screen pedals
        public bool stickTurns;         // touch: stick x turns the player instead of strafing
        public bool autoAim;            // touch / gamepad: snap to hostile targets
        public string actionLabel = "E";
        public void Clear() { moveX = moveY = 0; sprint = handbrake = fire = gas = brake = false; }
    }
}
