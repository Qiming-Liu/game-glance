import { findInReactTree, getReactRoot } from '@decky/ui';
import { LOG_PREFIX } from '../constants';

/**
 * Decky looks for Steam's router the moment Big Picture opens, usually before Steam has drawn it, and then waits a fixed
 * 5 s before looking again: Steam's own Home shows until then. This looks every second and has Decky patch the router as
 * soon as it is there. A Decky without that wait is left alone.
 */
interface RouterHook {
    gamepadRouterPatch?: unknown;
    patchGamepadRouter?(): Promise<void>;
    waitForUnlock?(): Promise<void>;
}
type Host = {
    __ROUTER_HOOK_INSTANCE?: RouterHook;
    securitystore?: { IsLockScreenActive?(): boolean };
    SteamClient?: { UI?: { RegisterForUIModeChanged?(cb: (mode: number) => void): { unregister(): void } } };
};

const GAMEPAD_MODE = 4;
export const LOOK_MS = 1000;
export const GIVE_UP_MS = 10000;

// The same test as Decky's own search.
function routerDrawn(): boolean {
    const root = getReactRoot(document.getElementById('root') as HTMLElement);
    return Boolean(findInReactTree(root, (node) =>
        typeof node?.pendingProps?.loggedIn === 'undefined' && node?.type?.toString().includes('Settings.Root()')));
}

export function startEarlyRouter(host: Host = globalThis as unknown as Host, drawn: () => boolean = routerDrawn): () => void {
    let timer: ReturnType<typeof setInterval> | undefined;
    const stop = () => {
        clearInterval(timer);
        timer = undefined;
    };

    const look = async (hook: RouterHook) => {
        // Behind the lock screen Decky checks every 500 ms by itself.
        if (hook.gamepadRouterPatch || host.securitystore?.IsLockScreenActive?.()) return stop();
        if (!drawn()) return;
        stop();
        await hook.patchGamepadRouter?.();
        if (!hook.gamepadRouterPatch) return;
        // Decky's own search still wakes after its 5 s and would patch a second time: hold it there, once.
        hook.waitForUnlock = () => {
            delete hook.waitForUnlock;
            return new Promise(() => undefined);
        };
    };

    const onMode = (mode: number) => {
        stop();
        const hook = host.__ROUTER_HOOK_INSTANCE;
        if (mode !== GAMEPAD_MODE || !hook || hook.gamepadRouterPatch) return;
        if (!/sleep\((5000|5e3)\)[^]*waitForUnlock/.test(String(hook.patchGamepadRouter))) return;
        const until = Date.now() + GIVE_UP_MS;
        timer = setInterval(() => {
            if (Date.now() > until) return stop();
            look(hook).catch((error) => {
                stop();
                console.warn(`${LOG_PREFIX} could not bring Decky's router patch forward`, error);
            });
        }, LOOK_MS);
    };

    let registration: { unregister(): void } | undefined;
    try {
        registration = host.SteamClient?.UI?.RegisterForUIModeChanged?.(onMode);
    } catch (error) {
        console.warn(`${LOG_PREFIX} could not follow Steam's UI mode`, error);
    }
    return () => {
        stop();
        registration?.unregister();
    };
}
