// Lets the alarm of Reminders be chosen from Spotify.
//
// While its song page is open, Reminders listens on this machine only. This
// asks there now and then, and once somebody answers it searches for them with
// the client's own calls: no developer account, no key, nothing leaves Spotify
// but the names, covers and links of songs. Reminders takes the connection from
// Spotify's own page alone (it checks the origin).
(function blackwallSongs() {
    const DOOR = "127.0.0.1:47893";
    const EVERY_MS = 1500;
    let open = null;

    const picture = (url) => (url || "").replace("spotify:image:", "https://i.scdn.co/image/");
    // A cover of about 300 px, or the first there is.
    const cover = (all) => picture(((all || []).find((one) => one.width === 300 || one.label === "standard") || (all || [])[0] || {}).url);
    const names = (artists) => (artists || []).map((a) => a.name || a.profile?.name).filter(Boolean).join(", ");
    const track = (t) => ({ uri: t.uri, title: t.name, about: names(t.artists), cover: cover(t.images || t.album?.images) });

    function found(one) {
        const kind = one.__typename;
        const by = names(one.artists?.items);
        if (kind === "Track") return { uri: one.uri, title: one.name, about: by, cover: cover(one.albumOfTrack?.coverArt?.sources) };
        if (kind === "Album") return { uri: one.uri, title: one.name, about: `Album, ${by}`, cover: cover(one.coverArt?.sources) };
        if (kind === "Playlist") return { uri: one.uri, title: one.name, about: "Playlist", cover: cover(one.images?.items?.[0]?.sources) };
        return null;
    }

    const asks = {
        async search(text) {
            const { GraphQL } = Spicetify;
            const said = await GraphQL.Request(GraphQL.Definitions.searchModalResults, {
                searchTerm: text, offset: 0, limit: 30, numberOfTopResults: 30,
                includeAudiobooks: false, includePreReleases: false, includeAuthors: false,
            });
            if (!said?.data?.searchV2) throw new Error("the search gave no answer");
            return said.data.searchV2.topResultsV2.itemsV2.map((one) => found(one.item.data)).filter(Boolean);
        },
        async recent() {
            const said = await Spicetify.Platform.PlayHistoryAPI.getContents({ offset: 0, limit: 50 });
            return said.items.filter((one) => one.type === "track" && !one.isLocal).map(track);
        },
        async liked() {
            const said = await Spicetify.Platform.LibraryAPI.getTracks({ offset: 0, limit: 50 });
            return said.items.filter((one) => one.uri.startsWith("spotify:track:")).map(track);
        },
        async playlists() {
            const said = await Spicetify.Platform.RootlistAPI.getContents({ limit: 50 });
            return said.items.filter((one) => one.type === "playlist")
                .map((one) => ({ uri: one.uri, title: one.name, about: "Playlist", cover: cover(one.images) }));
        },
    };

    async function answer(event) {
        const { id, ask, text } = JSON.parse(event.data);
        let said;
        try {
            if (!Object.hasOwn(asks, ask)) throw new Error("not known here");
            said = { id, items: await asks[ask](text) };
        } catch (problem) {
            said = { id, error: String(problem?.message || problem) };
        }
        if (open?.readyState === WebSocket.OPEN) open.send(JSON.stringify(said));
    }

    async function knock() {
        if (open || !Spicetify?.Platform?.LibraryAPI) return;
        try {
            await fetch(`http://${DOOR}/`, { mode: "no-cors", cache: "no-store" });
        } catch { return; }             // nobody is choosing a song
        if (open) return;
        open = new WebSocket(`ws://${DOOR}/songs`);
        open.onmessage = answer;
        open.onclose = () => { open = null; };
    }

    setInterval(knock, EVERY_MS);
})();
