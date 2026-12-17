// Plays a demo's scenes on the Xvfb stage and, with --record, films them.
//
//   DEMO_DIR=<demo> tsx director.ts            rehearse: unpaced, asserts every wait
//   DEMO_DIR=<demo> tsx director.ts --record   filmed take, paced to the narration
//   DEMO_DIR=<demo> tsx director.ts --verify   pre-roll checks and screenshots only
//   --scenes s1,s2   run a subset (rehearse only; needs a matching pre-roll)
//   --keep           leave the stage open at the end
//
// Reads <demo>/out/resolved.json (written by demo.py) and out/voice/. Writes out/takes/<stamp>/.

import {chromium, type BrowserContext, type Locator, type Page} from 'playwright';
import {spawn, type ChildProcess} from 'node:child_process';
import {existsSync, mkdirSync, mkdtempSync, readFileSync, writeFileSync} from 'node:fs';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {pathToFileURL} from 'node:url';

import {headerHtml} from './stage/header.ts';
import type {Action, Ctx, DemoConfig, Hook, Rect, Scene, Win} from './types.ts';

const HERE = new URL('.', import.meta.url).pathname;
const DEMO = process.env.DEMO_DIR;
if (!DEMO) {
    throw new Error('DEMO_DIR is not set; run through `make` in the demo folder');
}
const args = process.argv.slice(2);
const RECORD = args.includes('--record');
const VERIFY = args.includes('--verify');
const KEEP = args.includes('--keep');
const ONLY = args.includes('--scenes') ? new Set(args[args.indexOf('--scenes') + 1].split(',')) : null;
const PACED = RECORD;
const EMOJI_API_NAME: Record<string, string> = {thumbsup: '+1', thumbsdown: '-1'};

const cfg: DemoConfig = JSON.parse(readFileSync(join(DEMO, 'out/resolved.json'), 'utf8'));
const VOICE = join(DEMO, 'out/voice');
const readJson = (f: string) => (existsSync(f) ? JSON.parse(readFileSync(f, 'utf8')) : {});
const durations: Record<string, number> = readJson(join(VOICE, 'durations.json'));
const words: Record<string, Array<[string, number]>> = readJson(join(VOICE, 'words.json'));
const tail = cfg.meta.narration_tail_s;
const SCREEN = cfg.stage.screen;
const DISPLAY = cfg.stage.display;
const WINDOWS = Object.fromEntries(cfg.stage.windows.map((w) => [w.name, w])) as Record<string, Win>;

const stamp = new Date().toISOString().replace(/[:.]/g, '-').slice(0, 19);
const OUT = VERIFY ? join(DEMO, 'out/verify') : join(DEMO, 'out/takes', `${stamp}${RECORD ? '' : '-rehearse'}`);
mkdirSync(OUT, {recursive: true});

const runStart = Date.now();
const sleep = (ms: number) => new Promise<void>((r) => setTimeout(r, ms));
const jitter = (lo: number, hi: number) => lo + Math.random() * (hi - lo);
const log = (msg: string) => console.log(`${((Date.now() - runStart) / 1000).toFixed(1).padStart(6)}s  ${msg}`);

// ---------- REST ----------

const sessions = new Map<string, {token: string; uid: string}>();
async function session(server: string, user: string) {
    const key = `${server}:${user}`;
    if (!sessions.has(key)) {
        const r = await fetch(`${cfg.stack.servers[server].api}/api/v4/users/login`, {
            method: 'POST', body: JSON.stringify({login_id: user, password: cfg.stack.password}),
        });
        if (!r.ok) {
            throw new Error(`login ${key}: ${r.status}`);
        }
        sessions.set(key, {token: r.headers.get('token')!, uid: (await r.json()).id});
    }
    return sessions.get(key)!;
}
async function api(server: string, user: string, method: string, path: string, body?: unknown) {
    const s = await session(server, user);
    const r = await fetch(`${cfg.stack.servers[server].api}${path}`, {
        method,
        headers: {Authorization: `Bearer ${s.token}`, ...(body instanceof FormData ? {} : {'Content-Type': 'application/json'})},
        body: body === undefined ? undefined : body instanceof FormData ? body : JSON.stringify(body),
    });
    if (!r.ok) {
        throw new Error(`${method} ${path} as ${user}: ${r.status} ${(await r.text()).slice(0, 200)}`);
    }
    const text = await r.text();
    return text ? JSON.parse(text) : null;
}
const channelIds = new Map<string, string>();
async function channelId(server: string, teamChannel: string) {
    const key = `${server}:${teamChannel}`;
    if (!channelIds.has(key)) {
        const [team, channel] = teamChannel.split('/');
        channelIds.set(key, (await api(server, cfg.stack.api_user, 'GET', `/api/v4/teams/name/${team}/channels/name/${channel}`)).id);
    }
    return channelIds.get(key)!;
}

// Where an action's posts go: its window's server and channel, or an explicit server + channel.
function target(p: any): {server: string; channel: string; win?: Win} {
    const win = p.window ? WINDOWS[p.window] : undefined;
    if (p.window && !win) {
        throw new Error(`no stage window ${p.window}`);
    }
    const server = p.server ?? win?.server;
    const channel = p.channel ?? win?.channel;
    if (!server || !channel) {
        throw new Error(`action needs a mattermost window, or server and channel: ${JSON.stringify(p)}`);
    }
    return {server, channel, win};
}

// ---------- stage ----------

const procs: ChildProcess[] = [];
const contexts: BrowserContext[] = [];
const pages: Record<string, Page> = {};
const mouse: Record<string, {x: number; y: number}> = {};

async function startDisplay() {
    if (existsSync(`/tmp/.X11-unix/X${DISPLAY.slice(1)}`)) {
        throw new Error(`display ${DISPLAY} is in use (stale Xvfb?); stop it or set stage.display`);
    }
    procs.push(spawn('Xvfb', [DISPLAY, '-screen', '0', `${SCREEN.width}x${SCREEN.height}x24`, '-nolisten', 'tcp'], {stdio: 'ignore'}));
    await sleep(800);
}

async function openWindow(name: string, box: {x: number; y: number; w: number; h: number}, url: string, win?: Win) {
    // Chromium reads window position and size in device-independent pixels.
    const scale = win?.scale ?? 1;
    const hostRules = Object.values(cfg.stack.servers).filter((s) => !s.remote).map((s) => `MAP ${s.host} ${cfg.host}`).join(', ');
    const context = await chromium.launchPersistentContext(mkdtempSync(join(tmpdir(), `demo-${name}-`)), {
        headless: false,
        viewport: null,
        env: {...process.env, DISPLAY},
        args: [
            '--app=data:text/html,<body style="background:%23111">',
            `--window-position=${Math.round(box.x / scale)},${Math.round(box.y / scale)}`,
            `--window-size=${Math.round(box.w / scale)},${Math.round(box.h / scale)}`,
            `--force-device-scale-factor=${scale}`,
            '--test-type', '--disable-infobars', '--hide-scrollbars', '--disable-features=Translate',
            `--host-resolver-rules=${hostRules}`,
        ],
    });
    contexts.push(context);
    await context.addInitScript({path: join(HERE, 'stage/cursor.js')});
    if (win?.kind === 'mattermost') {
        // An external stack may leave the "open in the desktop app?" page and the browser notification
        // banner on.
        await context.addInitScript(() => localStorage.setItem('__landingPageSeen__', 'true'));
        const server = cfg.stack.servers[win.server!];
        if (cfg.stack.external) {
            await context.grantPermissions(['notifications'], {origin: server.url});
        }
        // Log in where the API is reachable, then hand the browser the session cookies for the server's
        // own host name (Playwright's request API ignores --host-resolver-rules). Mattermost sets the
        // cookies only for requests that look like the web app's (X-Requested-With).
        const r = await fetch(`${server.api}/api/v4/users/login`, {
            method: 'POST', headers: {'X-Requested-With': 'XMLHttpRequest'},
            body: JSON.stringify({login_id: win.user, password: cfg.stack.password}),
        });
        if (!r.ok) {
            throw new Error(`browser login ${win.user}: ${r.status}`);
        }
        await context.addCookies(r.headers.getSetCookie().map((c) => {
            const [pair] = c.split(';');
            const eq = pair.indexOf('=');
            return {name: pair.slice(0, eq), value: pair.slice(eq + 1), domain: server.host, path: '/'};
        }));
    }
    const page = context.pages()[0] ?? await context.newPage();
    const cdp = await context.newCDPSession(page);
    await cdp.send('Emulation.setFocusEmulationEnabled', {enabled: true});
    await page.goto(url);
    return page;
}

async function buildStage() {
    await startDisplay();
    const header = cfg.stage.header;
    const headerFile = header.html ?? join(DEMO!, 'out/stage-header.html');
    if (!header.html) {
        writeFileSync(headerFile, headerHtml(cfg));
    }
    pages.header = await openWindow('header', {x: 0, y: 0, w: SCREEN.width, h: header.height}, pathToFileURL(headerFile).href);
    for (const win of cfg.stage.windows) {
        pages[win.name] = await openWindow(win.name, win, win.url, win);
        mouse[win.name] = {x: win.w / 2, y: win.h * 0.66};
    }
    for (const win of cfg.stage.windows) {
        if (win.ready) {
            await pages[win.name].locator(win.ready).waitFor({timeout: 60000});
        }
    }
    await sleep(2000);
}

// ---------- recording ----------

let ffmpeg: ChildProcess | null = null;
let t0 = 0; // wall clock of the capture's first frame
async function startCapture() {
    ffmpeg = spawn('ffmpeg', ['-y', '-loglevel', 'error', '-progress', 'pipe:1',
        '-f', 'x11grab', '-draw_mouse', '0', '-framerate', '30', '-video_size', `${SCREEN.width}x${SCREEN.height}`, '-i', DISPLAY,
        '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '14', '-pix_fmt', 'yuv420p', join(OUT, 'capture.mp4')],
    {stdio: ['pipe', 'pipe', 'inherit']});
    await new Promise<void>((resolve) => {
        ffmpeg!.stdout!.on('data', (chunk: Buffer) => {
            const m = /out_time_us=(\d+)/.exec(chunk.toString());
            if (m && !t0 && Number(m[1]) > 0) {
                t0 = Date.now() - Number(m[1]) / 1000;
                resolve();
            }
        });
    });
}
async function stopCapture() {
    if (!ffmpeg) {
        return;
    }
    ffmpeg.stdin!.write('q');
    await new Promise((r) => ffmpeg!.on('exit', r));
}
const at = () => (t0 ? (Date.now() - t0) / 1000 : (Date.now() - runStart) / 1000);

// ---------- input ----------

function page(name: string) {
    if (!pages[name]) {
        throw new Error(`no stage window ${name}`);
    }
    return pages[name];
}
async function moveTo(win: string, target: Locator) {
    await target.scrollIntoViewIfNeeded();
    const b = (await target.boundingBox())!;
    const x = b.x + b.width * jitter(0.35, 0.6);
    const y = b.y + b.height * jitter(0.4, 0.6);
    const dist = Math.hypot(x - mouse[win].x, y - mouse[win].y);
    await page(win).mouse.move(x, y, {steps: Math.max(12, Math.round(dist / 18))});
    mouse[win] = {x, y};
}
async function click(win: string, target: Locator) {
    await moveTo(win, target);
    await sleep(jitter(120, 220));
    await page(win).mouse.down();
    await sleep(60);
    await page(win).mouse.up();
}
async function typeHuman(win: string, text: string) {
    for (const ch of text) {
        await page(win).keyboard.type(ch);
        await sleep(PACED ? jitter(28, 52) + (/[ ,.:]/.test(ch) ? jitter(20, 70) : 0) : 5);
    }
}
async function submit(win: string, box = '#post_textbox') {
    // The autocomplete list can open after a fast typist finishes and swallow Enter, so confirm the send.
    await sleep(PACED ? 350 : 100);
    const input = page(win).locator(box);
    for (let attempt = 0; attempt < 3; attempt++) {
        if (await page(win).locator('#suggestionList').isVisible().catch(() => false)) {
            await page(win).keyboard.press('Escape');
            await sleep(150);
        }
        await page(win).keyboard.press('Enter');
        for (let i = 0; i < 15; i++) {
            if (!(await input.inputValue().catch(() => ''))) {
                return;
            }
            await sleep(100);
        }
    }
    throw new Error(`message in ${win} was not sent (still in ${box})`);
}

// ---------- refs, waits ----------

const refs = new Map<string, string>();
const lastEphemeral: Record<string, Locator> = {};
const postLocator = (win: string, contains: string) => page(win).locator('[id^="post_"]').filter({hasText: contains}).last();

async function latestPostBy(server: string, channel: string, user: string, text: string) {
    const s = await session(server, user);
    const deadline = Date.now() + 10000;
    while (Date.now() < deadline) {
        const pl = await api(server, cfg.stack.api_user, 'GET', `/api/v4/channels/${await channelId(server, channel)}/posts?per_page=20`);
        const hit = pl.order.map((id: string) => pl.posts[id]).find((p: any) => p.user_id === s.uid && p.message === text);
        if (hit) {
            return hit.id as string;
        }
        await sleep(200);
    }
    throw new Error(`post by ${user} not found: ${text.slice(0, 40)}`);
}
async function waitUntil(what: string, fn: () => Promise<boolean>, timeoutMs = 30000) {
    const deadline = Date.now() + timeoutMs;
    while (Date.now() < deadline) {
        if (await fn()) {
            return;
        }
        await sleep(200);
    }
    throw new Error(`timed out: ${what}`);
}

// ---------- markers for the edit ----------

const markers = {
    record: RECORD, screen: SCREEN, sync: 0,
    windows: cfg.stage.windows.map(({name, x, y, w, h, scale}) => ({name, x, y, w, h, scale})),
    scenes: [] as Array<{id: string; title: string; kind: 'stage' | 'card'; start: number; end: number; narration: number}>,
    zooms: [] as Array<{scene: string; start: number; hold: number; rect: Rect; level?: string}>,
    actions: [] as Array<{scene: string; t: number; action: string}>,
    cuts: [] as Array<{scene: string; start: number; end: number}>,
};
// A `cut: true` action keeps this much of its wait on each side of the cut.
const CUT_KEEP_HEAD = 0.6;
const CUT_KEEP_TAIL = 0.4;
async function stageRect(win: string, target: Locator): Promise<Rect> {
    const b = await target.boundingBox();
    if (!b) {
        throw new Error(`zoom target in ${win} is not visible`);
    }
    const w = WINDOWS[win];
    return {x: Math.round(w.x + b.x * w.scale), y: Math.round(w.y + b.y * w.scale),
        w: Math.round(b.width * w.scale), h: Math.round(b.height * w.scale)};
}

// ---------- actions ----------

let sceneStart = 0;
let sceneId = '';

function cueTime(scene: Scene, phrase: string) {
    const norm = (w: string) => w.toLowerCase().replace(/[^a-z0-9']/g, '');
    const want = phrase.split(/\s+/).map(norm);
    const toks = words[scene.id] ?? [];
    for (let i = 0; i + want.length <= toks.length; i++) {
        if (want.every((w, j) => norm(toks[i + j][0]) === w)) {
            return toks[i][1];
        }
    }
    throw new Error(`${scene.id}: cue "${phrase}" not in narration (re-run make voice after editing narration)`);
}

function zoomTarget(win: string, on: string): Locator {
    if (on === 'ephemeral') {
        if (!lastEphemeral[win]) {
            throw new Error(`zoom on ephemeral in ${win}: run wait_ephemeral first`);
        }
        return lastEphemeral[win];
    }
    const [kind, ...rest] = on.split(':');
    const arg = rest.join(':');
    switch (kind) {
    case 'post':
        return page(win).locator(`#post_${refs.get(arg)}`);
    case 'selector':
        return page(win).locator(arg).first();
    case 'text':
        return page(win).getByText(arg, {exact: false}).first();
    default:
        throw new Error(`zoom.on must be ephemeral, post:<ref>, selector:<css> or text:<string>, not ${on}`);
    }
}

const ctx: Ctx = {
    cfg, pages, paced: PACED, record: RECORD, out: OUT, refs, markers,
    sleep, jitter, log, at, api, channelId, waitUntil, click, moveTo, typeHuman, submit, stageRect,
    sceneStart: () => sceneStart,
};
let hook: Hook = {};

async function run(scene: Scene, a: Action) {
    const [verb, p] = Object.entries(a)[0] as [string, any];
    if (PACED && p && typeof p === 'object' && p.at) {
        const due = sceneStart + (cueTime(scene, p.at) - (p.lead ?? 0)) * 1000;
        if (due > Date.now()) {
            await sleep(due - Date.now());
        }
    }
    markers.actions.push({scene: scene.id, t: at(), action: verb});
    log(`${scene.id} ${verb} ${p && typeof p === 'object' ? String(p.text ?? p.contains ?? p.ref ?? p.emoji ?? p.path ?? p.selector ?? '').slice(0, 50) : p}`);
    const began = at();
    await perform(scene, verb, p);
    if (PACED && p && typeof p === 'object' && p.cut) {
        // The edit drops this stretch of the wait; the narration clock skips it too, so later cues still land.
        const start = began + CUT_KEEP_HEAD;
        const end = at() - CUT_KEEP_TAIL;
        if (end - start > 0.5) {
            markers.cuts.push({scene: scene.id, start, end});
            sceneStart += (end - start) * 1000;
            log(`${scene.id} cut ${(end - start).toFixed(1)}s of waiting`);
        }
    }
}

async function perform(scene: Scene, verb: string, p: any) {
    const win = p?.window as string;

    if (hook.actions?.[verb]) {
        await hook.actions[verb](ctx, p, scene);
        return;
    }
    switch (verb) {
    case 'card':
    case 'reveal':
        return;
    case 'pause':
        await sleep((PACED ? p : Math.min(p, 0.3)) * 1000);
        return;
    case 'type': {
        const t = target(p);
        await click(win, page(win).locator(p.into ?? '#post_textbox'));
        await typeHuman(win, p.text);
        if (p.submit) {
            await submit(win, p.into ?? '#post_textbox');
        }
        if (p.ref) {
            refs.set(p.ref, await latestPostBy(t.server, t.channel, t.win!.user!, p.text));
        }
        return;
    }
    case 'paste': {
        // Types up to the first CJK character, then pastes the rest, as a forwarded message would arrive.
        const chars = [...p.text];
        let cut = chars.findIndex((ch: string) => ch.codePointAt(0)! > 0x2e7f);
        cut = cut < 0 ? 0 : cut;
        await click(win, page(win).locator(p.into ?? '#post_textbox'));
        await typeHuman(win, chars.slice(0, cut).join(''));
        await sleep(PACED ? 400 : 50);
        await page(win).keyboard.insertText(chars.slice(cut).join(''));
        if (p.submit) {
            await submit(win, p.into ?? '#post_textbox');
        }
        if (p.ref) {
            const t = target(p);
            refs.set(p.ref, await latestPostBy(t.server, t.channel, t.win!.user!, p.text));
        }
        return;
    }
    case 'api_post': {
        const t = target(p);
        const cid = await channelId(t.server, t.channel);
        const body: Record<string, unknown> = {channel_id: cid, message: p.text};
        if (p.root_ref) {
            body.root_id = refs.get(p.root_ref);
        }
        if (p.file) {
            const form = new FormData();
            form.append('channel_id', cid);
            const bytes = readFileSync(join(DEMO!, p.file));
            form.append('files', new Blob([bytes]), p.file.split('/').pop());
            const up = await api(t.server, p.user, 'POST', '/api/v4/files', form);
            body.file_ids = up.file_infos.map((f: any) => f.id);
        }
        const post = await api(t.server, p.user, 'POST', '/api/v4/posts', body);
        if (p.ref) {
            refs.set(p.ref, post.id);
        }
        return;
    }
    case 'api_edit': {
        const t = target(p);
        await api(t.server, p.user, 'PUT', `/api/v4/posts/${refs.get(p.ref)}/patch`, {message: p.text});
        return;
    }
    case 'react': {
        const id = refs.get(p.ref);
        if (!id) {
            throw new Error(`react: no post ref ${p.ref}`);
        }
        await moveTo(win, page(win).locator(`#post_${id}`));
        await sleep(PACED ? 500 : 150);
        await click(win, page(win).locator(`#CENTER_reaction_${id}`));
        await page(win).locator('#emojiPickerSearch').waitFor();
        await typeHuman(win, p.emoji);
        // The picker's data-testid is not the emoji name: search, then take the first hit.
        const item = page(win).locator('[data-testid="emojiItem"]').first();
        await item.waitFor();
        await sleep(PACED ? 300 : 50);
        await click(win, item);
        await sleep(400);
        await moveTo(win, page(win).locator('#post_textbox'));
        return;
    }
    case 'click': {
        const loc = p.selector ? page(win).locator(p.selector).first() : page(win).getByText(p.text, {exact: !!p.exact}).first();
        await loc.waitFor({timeout: (p.timeout_s ?? 15) * 1000});
        await click(win, loc);
        return;
    }
    case 'press':
        await page(win).keyboard.press(p.key);
        return;
    case 'goto': {
        await page(win).goto(cfg.stack.servers[WINDOWS[win].server!].url + p.path);
        if (WINDOWS[win].ready) {
            await page(win).locator(WINDOWS[win].ready!).waitFor({timeout: 30000});
        }
        return;
    }
    case 'wait_post': {
        const loc = postLocator(win, p.contains);
        await loc.waitFor({timeout: (p.timeout_s ?? 30) * 1000});
        if (p.with_file) {
            await loc.locator('img').first().waitFor({timeout: 30000});
        }
        return;
    }
    case 'wait_reaction': {
        const t = target(p);
        const id = refs.get(p.ref)!;
        const name = EMOJI_API_NAME[p.emoji] ?? p.emoji;
        await waitUntil(`${p.emoji} on ${win}`, async () => {
            const rs = await api(t.server, cfg.stack.api_user, 'GET', `/api/v4/posts/${id}/reactions`);
            return (rs ?? []).some((r: any) => r.emoji_name === name);
        });
        await page(win).locator(`#post_${id} .post-reaction-list`).waitFor({timeout: 10000}).catch(() => {});
        return;
    }
    case 'wait_ephemeral': {
        const loc = postLocator(win, p.contains);
        await loc.waitFor({timeout: (p.timeout_s ?? 30) * 1000});
        lastEphemeral[win] = loc;
        return;
    }
    case 'wait_text': {
        const loc = p.selector ? page(win).locator(p.selector).filter(p.contains ? {hasText: p.contains} : {}).first()
            : page(win).getByText(p.contains, {exact: false}).first();
        await loc.waitFor({timeout: (p.timeout_s ?? 30) * 1000});
        return;
    }
    case 'assert_absent': {
        await sleep(PACED ? 500 : 1500);
        if (await postLocator(win, p.contains).count()) {
            throw new Error(`${scene.id}: "${p.contains}" should not be in ${win}`);
        }
        return;
    }
    case 'zoom': {
        const rect = await stageRect(win, zoomTarget(win, p.on));
        markers.zooms.push({scene: scene.id, start: at(), hold: p.hold_s, rect, level: p.level});
        await sleep((PACED ? p.hold_s : 0.2) * 1000);
        return;
    }
    default:
        throw new Error(`unknown action ${verb} (not built in, and the demo's actions hook does not define it)`);
    }
}

async function preflight() {
    for (const win of cfg.stage.windows) {
        if (cfg.stack.external || win.kind !== 'mattermost' || !win.channel) {
            continue;
        }
        const allowed = cfg.preroll.backstory.filter((b) => b.server === win.server && b.channel === win.channel)
            .reduce((n, b) => n + b.posts.length, 0);
        const pl = await api(win.server!, 'admin', 'GET', `/api/v4/channels/${await channelId(win.server!, win.channel)}/posts?per_page=50`);
        if (pl.order.length > allowed) {
            throw new Error(`${win.name}: ${win.channel} has ${pl.order.length} posts, pre-roll has ${allowed}: run make reset`);
        }
    }
    await hook.preflight?.(ctx);
}

async function verify() {
    const results: boolean[] = [];
    const checks: DemoConfig['preroll']['checks'] = [
        ...cfg.stage.windows.filter((w) => w.kind === 'mattermost').flatMap((w) => [
            {window: w.name, absent: 'joined the channel'}, {window: w.name, absent: 'Preview Mode'},
            ...(cfg.stack.license ? [{window: w.name, absent: 'ENTRY EDITION'}] : [])]),
        ...cfg.preroll.checks,
    ];
    for (const c of checks) {
        const loc = page(c.window).getByText(c.visible ?? c.absent!, {exact: false}).first();
        const seen = await loc.waitFor({timeout: c.visible ? 5000 : 1000}).then(() => true, () => false);
        const ok = c.visible ? seen : !seen;
        results.push(ok);
        log(`${ok ? 'PASS' : 'FAIL'}  ${c.window}: ${c.visible ? 'shows' : 'does not show'} "${c.visible ?? c.absent}"`);
    }
    await hook.verify?.(ctx, (name: string, ok: boolean) => {
        results.push(ok);
        log(`${ok ? 'PASS' : 'FAIL'}  ${name}`);
    });
    for (const name of Object.keys(pages)) {
        await pages[name].screenshot({path: join(OUT, `${name}.png`)});
    }
    const failed = results.filter((ok) => !ok).length;
    log(`${results.length - failed}/${results.length} pre-roll checks passed; screenshots in ${OUT}`);
    if (failed) {
        throw new Error('pre-roll checks failed');
    }
}

async function main() {
    if (cfg.stage.actions_hook) {
        hook = await import(pathToFileURL(join(DEMO!, cfg.stage.actions_hook)).href);
    }
    await preflight();
    await buildStage();
    if (VERIFY) {
        await verify();
        return;
    }
    if (RECORD) {
        await startCapture();
        await sleep(1500);
        // ffmpeg's progress clock lags the grab; the edit finds this flash to align markers.
        await pages.header.evaluate(() => { document.body.style.background = '#ff00ff'; });
        markers.sync = at();
        await sleep(300);
        await pages.header.evaluate(() => { document.body.style.background = ''; });
        await sleep(1200);
    }
    for (const scene of cfg.scenes) {
        if (ONLY && !ONLY.has(scene.id)) {
            continue;
        }
        const card = !!scene.card;
        sceneStart = Date.now();
        sceneId = scene.id;
        const start = at();
        for (const a of scene.actions) {
            await run(scene, a);
        }
        if (PACED && !card) {
            const due = sceneStart + (durations[scene.id] + tail) * 1000;
            if (due > Date.now()) {
                await sleep(due - Date.now());
            }
        }
        markers.scenes.push({id: scene.id, title: scene.title, kind: card ? 'card' : 'stage', start, end: at(),
            narration: durations[scene.id]});
        if (!card) {
            log(`${scene.id} done (${(at() - start).toFixed(1)}s, narration ${durations[scene.id]}s)`);
        }
    }
    if (RECORD) {
        await sleep(1500);
    }
}

let failed = false;
try {
    await main();
} catch (e) {
    failed = true;
    log(`FAILED${sceneId ? ` in ${sceneId}` : ''}: ${(e as Error).message}`);
    for (const name of Object.keys(pages)) {
        await pages[name].screenshot({path: join(OUT, `fail-${name}.png`)}).catch(() => {});
    }
} finally {
    await stopCapture();
    if (!VERIFY) {
        writeFileSync(join(OUT, 'markers.json'), JSON.stringify(markers, null, 2) + '\n');
    }
    if (KEEP && !failed) {
        log('stage left open; Ctrl-C to close');
        await new Promise(() => {});
    }
    await hook.teardown?.(ctx).catch(() => {});
    for (const c of contexts) {
        await c.close().catch(() => {});
    }
    for (const p of procs) {
        p.kill();
    }
    log(`${failed ? 'FAILED' : VERIFY ? 'verify passed' : 'take complete'}: ${OUT}`);
    process.exit(failed ? 1 : 0);
}
