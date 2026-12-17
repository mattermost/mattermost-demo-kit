// Shapes of out/resolved.json (see engine/demokit/config.py) and the hook interface.
import type {Locator, Page} from 'playwright';

export type Rect = {x: number; y: number; w: number; h: number};

export type Win = Rect & {
    name: string;
    kind: 'mattermost' | 'url';
    url: string;
    scale: number;
    ready: string | null;
    server?: string;
    user?: string;
    path?: string;
    channel?: string | null;
    label?: {title?: string; subtitle?: string; badge?: string; color?: string};
};

export type Action = Record<string, any>;
export type Scene = {id: string; title: string; narration: string; actions: Action[]; card: {html?: string; type?: 'title' | 'section' | 'end'} | null};

export type DemoConfig = {
    meta: {title: string; slug: string; voice: string; narration_tail_s: number};
    host: string;            // where published ports are reachable: 127.0.0.1, or host.docker.internal in the recorder
    paths: {demo: string; kit: string; out: string; cache: string};
    vars: Record<string, string>;
    stack: {
        project: string;
        password: string;
        external: boolean;       // the servers belong to something else: no admin, no pre-roll posts
        api_user: string;        // who the director signs in as for lookups: admin, or the camera user when external
        license?: string;
        // remote: reached at its own url (stack.servers.<name>.url), not through a published port
        servers: Record<string, {host: string; port?: number; url: string; api: string; site_name: string; remote: boolean}>;
    };
    cast: Record<string, {server: string; name: string; role?: string}>;
    preroll: {
        backstory: Array<{server: string; channel: string; posts: Array<{user: string; text: string}>}>;
        checks: Array<{window: string; visible?: string; absent?: string}>;
    };
    stage: {
        screen: {width: number; height: number};
        display: string;
        header: {height: number; html?: string; center?: string};
        windows: Win[];
        actions_hook?: string;
    };
    scenes: Scene[];
};

// What a demo's actions hook (stage.actions_hook) receives.
export type Ctx = {
    cfg: DemoConfig;
    pages: Record<string, Page>;
    paced: boolean;          // true while recording: honour real timing
    record: boolean;
    out: string;             // this take's folder
    refs: Map<string, string>;  // post refs -> post ids
    markers: {zooms: Array<{scene: string; start: number; hold: number; rect: Rect; level?: string}>};
    sleep(ms: number): Promise<void>;
    jitter(lo: number, hi: number): number;
    log(msg: string): void;
    at(): number;            // seconds into the capture
    sceneStart(): number;    // wall clock (ms) when the current scene started
    api(server: string, user: string, method: string, path: string, body?: unknown): Promise<any>;
    channelId(server: string, teamChannel: string): Promise<string>;
    waitUntil(what: string, fn: () => Promise<boolean>, timeoutMs?: number): Promise<void>;
    click(win: string, target: Locator): Promise<void>;
    moveTo(win: string, target: Locator): Promise<void>;
    typeHuman(win: string, text: string): Promise<void>;
    submit(win: string, box?: string): Promise<void>;
    stageRect(win: string, target: Locator): Promise<Rect>;
};

export type Hook = {
    actions?: Record<string, (ctx: Ctx, params: any, scene: Scene) => Promise<void>>;
    preflight?: (ctx: Ctx) => Promise<void>;     // after the stack check, before the stage opens
    verify?: (ctx: Ctx, check: (name: string, ok: boolean) => void) => Promise<void>;
    teardown?: (ctx: Ctx) => Promise<void>;
};
