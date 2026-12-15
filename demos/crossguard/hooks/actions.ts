// CrossGuard-only director actions: follow the stand-in guard's decision feed.
import type {Ctx, Hook} from '../../../engine/director/types.ts';

let GUARD = '';
type GuardEvent = {verdict: string; display: string; seenAt: number};
const events: GuardEvent[] = [];

async function follow(ctx: Ctx) {
    const r = await fetch(`${GUARD}/events`);
    const reader = r.body!.getReader();
    const decoder = new TextDecoder();
    let buf = '';
    for (;;) {
        const {value, done} = await reader.read();
        if (done) {
            return;
        }
        buf += decoder.decode(value, {stream: true});
        let cut;
        while ((cut = buf.indexOf('\n\n')) >= 0) {
            const frame = buf.slice(0, cut);
            buf = buf.slice(cut + 2);
            if (frame.split('\n').some((l) => l.startsWith('event:'))) {
                continue; // snapshot, reset and keepalive frames
            }
            const data = frame.split('\n').filter((l) => l.startsWith('data:')).map((l) => l.slice(5)).join('');
            if (data) {
                events.push({...JSON.parse(data), seenAt: Date.now()});
            }
        }
    }
}

export const preflight: Hook['preflight'] = async (ctx) => {
    GUARD = `http://${ctx.cfg.host}:28080`;
    // Pre-roll deletes sync to the guard lazily; let it go quiet so they stay out of the take.
    let last = '';
    for (let quiet = 0; quiet < 8;) {
        const now = JSON.stringify(await (await fetch(`${GUARD}/healthz`)).json());
        quiet = now === last ? quiet + 1 : 0;
        last = now;
        await ctx.sleep(1000);
    }
    await fetch(`${GUARD}/reset`, {method: 'POST'});
    follow(ctx).catch((e) => ctx.log(`guard feed ended: ${e}`));
};

export const actions: Hook['actions'] = {
    wait_guard: async (ctx, p) => {
        const since = ctx.sceneStart();
        await ctx.waitUntil(`guard ${p.verdict} ${p.display}`, async () =>
            events.some((e) => e.seenAt >= since && e.verdict === p.verdict && e.display === p.display));
    },
};

export const verify: Hook['verify'] = async (ctx, check) => {
    GUARD = `http://${ctx.cfg.host}:28080`;
    const h = await (await fetch(`${GUARD}/healthz`)).json().catch(() => null);
    check('guard answers /healthz', !!h);
};
