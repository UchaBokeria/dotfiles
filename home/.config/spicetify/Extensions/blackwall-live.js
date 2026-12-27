// Recolour a running Spotify when setwall changes the theme.
//
// setwall runs `spicetify refresh`, which rewrites colors.css and user.css in
// the client's own folder, but the open window keeps the copies it loaded.
// This checks those two files and swaps in the new version of whichever
// changed. Nothing is restarted, so music keeps playing.
(function blackwallLive() {
    const EVERY_MS = 3000;
    const seen = {};

    async function check(name) {
        const response = await fetch(`${name}?t=${Date.now()}`, { cache: "no-store" });
        if (!response.ok) return;
        const css = await response.text();
        if (!css.trim() || css === seen[name]) return;
        const first = !(name in seen);
        seen[name] = css;
        if (first) return;

        const old = [...document.querySelectorAll("link.userCSS")]
            .find((link) => link.getAttribute("href").split("?")[0] === name);
        if (!old) return;
        const fresh = old.cloneNode();
        fresh.href = `${name}?t=${Date.now()}`;
        // The old sheet stays until the new one is in, so there is no flash.
        fresh.onload = () => old.remove();
        fresh.onerror = () => { fresh.remove(); delete seen[name]; };
        old.after(fresh);
    }

    setInterval(() => {
        for (const name of ["colors.css", "user.css"]) check(name).catch(() => {});
    }, EVERY_MS);
})();
