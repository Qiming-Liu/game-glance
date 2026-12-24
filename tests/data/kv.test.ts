import { describe, expect, it, vi } from 'vitest';
import { memoryKv, rememberMisses } from '../../src/data/kv';

const setup = () => {
    const kv = memoryKv();
    const get = vi.spyOn(kv, 'get');
    return { kv, get, store: rememberMisses(kv) };
};

describe('rememberMisses', () => {
    it('asks once for a key that is not there, every time for one that is', async () => {
        const { kv, get, store } = setup();
        await kv.set('there', 1);
        for (let i = 0; i < 3; i++) {
            expect(await store.get('missing')).toBeNull();
            expect(await store.get('there')).toBe(1);
        }
        expect(get.mock.calls.filter(([key]) => key === 'missing')).toHaveLength(1);
        expect(get.mock.calls.filter(([key]) => key === 'there')).toHaveLength(3);
    });
    it('finds a missing key once it is written, and misses it again once deleted', async () => {
        const { store } = setup();
        expect(await store.get('k')).toBeNull();
        await store.set('k', 5);
        expect(await store.get('k')).toBe(5);
        await store.delete('k');
        expect(await store.get('k')).toBeNull();
        await store.set('k', 6);
        await store.deletePrefix('k');
        expect(await store.get('k')).toBeNull();
    });
    it('does not remember a miss answered while the key was being written', async () => {
        const { get, store } = setup();
        let answer!: (value: unknown) => void;
        get.mockImplementationOnce(() => new Promise((resolve) => { answer = resolve; }));
        const early = store.get('k');
        await store.set('k', 7);
        answer(null);
        expect(await early).toBeNull();
        expect(await store.get('k')).toBe(7);
    });
    it('asks again after a failed read', async () => {
        const { get, store } = setup();
        get.mockRejectedValueOnce(new Error('no backend'));
        await expect(store.get('k')).rejects.toThrow('no backend');
        expect(await store.get('k')).toBeNull();
        expect(get).toHaveBeenCalledTimes(2);
    });
});
