// Director actions only __DEMO__ needs. Prefer the built-ins (docs/script-format.md).
import type {Hook} from '../../../engine/director/types.ts';

export const actions: Hook['actions'] = {
    // open_widget: async (ctx, p) => {
    //     const page = ctx.pages[p.window];
    //     await ctx.click(p.window, page.locator('[aria-label="Widget"]'));
    //     await page.locator('.widget-panel').waitFor();
    // },
};
