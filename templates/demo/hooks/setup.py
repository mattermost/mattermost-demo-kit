"""Plugin-specific pre-roll for __DEMO__. Runs after users, teams, license, plugins and roles;
before setup posts are cleared and backstory is seeded. See docs/script-format.md."""


def setup(ctx):
    s = ctx.servers["main"]
    # Plugin routes register a moment after enable, so retry the first call:
    # ctx.retry(lambda: s.admin.post("/plugins/<plugin-id>/api/v1/..."))
    # s.admin.put("/api/v4/config/patch", {"PluginSettings": {"Plugins": {"<plugin-id>": {...}}}})


def after_preroll(ctx):
    pass
