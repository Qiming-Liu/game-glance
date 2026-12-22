import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

vi.mock('@decky/ui', () => ({ findInReactTree: vi.fn(), getReactRoot: vi.fn() }));

import { LOOK_MS, startEarlyRouter } from '../../src/logic/earlyRouter';

const sleep = (ms: number) => new Promise((done) => setTimeout(done, ms));

/** Decky 4.0's RouterHook, as far as this module uses it. */
class Hook {
    gamepadRouterPatch: unknown;
    patches = 0;
    constructor(private drawn: () => boolean) {}
    async waitForUnlock() { /* unlocked */ }
    async patchGamepadRouter() {
        await this.waitForUnlock();
        while (!this.drawn()) {
            await sleep(5000);
            await this.waitForUnlock();
        }
        this.patches++;
        this.gamepadRouterPatch = {};
    }
}

function open(locked = false) {
    const state = { drawn: false };
    const hook = new Hook(() => state.drawn);
    let onMode: (mode: number) => void = () => undefined;
    const unregister = vi.fn();
    const stop = startEarlyRouter({
        __ROUTER_HOOK_INSTANCE: hook,
        securitystore: { IsLockScreenActive: () => locked },
        SteamClient: { UI: { RegisterForUIModeChanged: (cb) => { onMode = cb; return { unregister }; } } },
    }, () => state.drawn);
    return { state, hook, stop, unregister, mode(mode: number) { if (mode === 4) void hook.patchGamepadRouter(); onMode(mode); } };
}

describe('startEarlyRouter', () => {
    beforeEach(() => { vi.useFakeTimers(); });
    afterEach(() => { vi.useRealTimers(); });

    it('patches as soon as the router is drawn, and only once', async () => {
        const f = open();
        f.mode(4);
        await vi.advanceTimersByTimeAsync(600);
        expect(f.hook.patches).toBe(0);
        f.state.drawn = true;
        await vi.advanceTimersByTimeAsync(LOOK_MS);
        expect(f.hook.patches).toBe(1);
        await vi.advanceTimersByTimeAsync(20000);
        expect(f.hook.patches).toBe(1);
        expect(Object.prototype.hasOwnProperty.call(f.hook, 'waitForUnlock')).toBe(false);
    });

    it('leaves a router Decky found at once alone', async () => {
        const f = open();
        f.state.drawn = true;
        f.mode(4);
        await vi.advanceTimersByTimeAsync(20000);
        expect(f.hook.patches).toBe(1);
    });

    it('leaves the desktop, a locked screen and an unloaded plugin to Decky', async () => {
        const desktop = open();
        desktop.state.drawn = true;
        desktop.mode(7);
        const locked = open(true);
        locked.mode(4);
        const unloaded = open();
        unloaded.mode(4);
        unloaded.stop();
        await vi.advanceTimersByTimeAsync(0);
        locked.state.drawn = unloaded.state.drawn = true;
        await vi.advanceTimersByTimeAsync(4000);
        expect([desktop.hook.patches, locked.hook.patches, unloaded.hook.patches]).toEqual([0, 0, 0]);
        expect(unloaded.unregister).toHaveBeenCalled();
    });
});
