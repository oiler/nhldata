// The /plays page (v3.6.0): reads one game's plays, timelines, and roster from
// the public play bucket, in the browser, and returns rows for the page's table.
// Dash calls window.dash_clientside.plays.render as a clientside callback; the
// Parquet reader is a vendored ES module, loaded only when the page needs it.
//
// Every value from the bucket is shown as text in a DataTable, never as HTML.
(function () {
  "use strict";

  var READER = "/assets/vendor/hyparquet-1.35.1.mjs";
  var MANIFEST_TTL_MS = 5 * 60 * 1000;
  var MAX_FILE_BYTES = 200 * 1024 * 1024;
  var SET_ID_RE = /^\d{8}T\d{6}Z$/;
  var GAME_RE = /^(\d{4})\d{6}$/;
  var SHOT_EVENTS = ["shot-on-goal", "missed-shot", "blocked-shot", "goal"];

  var readerPromise = null;
  var manifestCache = null; // {base, at, value}
  var games = new Map(); // "base|game" -> Promise of {plays, timeline, roster}
  var files = new Map(); // url -> Promise of {file, metadata}

  function reader() {
    if (!readerPromise) readerPromise = import(READER);
    return readerPromise;
  }

  async function manifest(base) {
    var now = Date.now();
    if (manifestCache && manifestCache.base === base && now - manifestCache.at < MANIFEST_TTL_MS) {
      return manifestCache.value;
    }
    var res = await fetch(base + "/manifest.json", { cache: "no-cache" });
    if (!res.ok) throw new Error("manifest: HTTP " + res.status);
    var m = await res.json();
    if (!m || typeof m.set_id !== "string" || !SET_ID_RE.test(m.set_id) || !Array.isArray(m.files)) {
      throw new Error("manifest: unexpected shape");
    }
    manifestCache = { base: base, at: now, value: m };
    return m;
  }

  // One Parquet file, opened once per page view: its size comes from the
  // manifest, so the reader needs no extra request to learn it.
  function openFile(hp, base, m, path) {
    var entry = m.files.find(function (f) { return f.path === path; });
    if (!entry || !Number.isInteger(entry.size) || entry.size <= 0 || entry.size > MAX_FILE_BYTES) {
      throw new Error("manifest has no usable " + path);
    }
    var url = base + "/sets/" + m.set_id + "/" + path;
    if (!files.has(url)) {
      files.set(url, (async function () {
        var file = hp.cachedAsyncBuffer(await hp.asyncBufferFromUrl({ url: url, byteLength: entry.size }));
        var metadata = await hp.parquetMetadataAsync(file, { initialFetchSize: 64 * 1024 });
        return { file: file, metadata: metadata };
      })());
      files.get(url).catch(function () { files.delete(url); });
    }
    return files.get(url);
  }

  // The rows for one game: read only the row groups whose game_id range holds it.
  async function gameRows(hp, opened, game) {
    var md = opened.metadata;
    var start = 0;
    var rows = [];
    for (var i = 0; i < md.row_groups.length; i++) {
      var rg = md.row_groups[i];
      var n = Number(rg.num_rows);
      var col = rg.columns.find(function (c) { return c.meta_data.path_in_schema[0] === "game_id"; });
      var st = col && col.meta_data.statistics;
      var lo = st ? Number(st.min_value !== undefined ? st.min_value : st.min) : -Infinity;
      var hi = st ? Number(st.max_value !== undefined ? st.max_value : st.max) : Infinity;
      if (game >= lo && game <= hi) {
        var got = await hp.parquetReadObjects({
          file: opened.file, metadata: md, compressors: hp.compressors,
          rowStart: start, rowEnd: start + n,
        });
        for (var j = 0; j < got.length; j++) if (Number(got[j].game_id) === game) rows.push(got[j]);
      }
      start += n;
    }
    return rows;
  }

  function loadGame(base, game, season) {
    var key = base + "|" + game;
    if (!games.has(key)) {
      games.set(key, (async function () {
        var hp = await reader();
        var m = await manifest(base);
        var parts = await Promise.all(["plays", "timelines", "rosters"].map(async function (name) {
          var opened = await openFile(hp, base, m, season + "/" + name + ".parquet");
          return gameRows(hp, opened, game);
        }));
        return { plays: parts[0], timeline: parts[1], roster: parts[2] };
      })());
      games.get(key).catch(function () { games.delete(key); });
    }
    return games.get(key);
  }

  function name(roster, id) {
    if (id === null || id === undefined) return null;
    var p = roster.get(Number(id));
    if (!p) return "#" + id;
    var num = p.sweater_number === null || p.sweater_number === undefined ? "" : " #" + p.sweater_number;
    return (p.last_name || p.first_name || String(id)) + num;
  }

  function onIce(roster, skaters, goalie) {
    var names = (skaters || "").split("|").filter(Boolean).map(function (id) { return name(roster, id); });
    names.push(goalie === null || goalie === undefined ? "no goalie" : "G " + name(roster, goalie));
    return names.join(", ");
  }

  function players(roster, p) {
    var n = function (id) { return name(roster, id); };
    var main = n(p.scoring_player_id) || n(p.shooting_player_id) || n(p.hitting_player_id)
      || n(p.winning_player_id) || n(p.committed_by_player_id) || n(p.player_id);
    var parts = main ? [main] : [];
    var assists = [n(p.assist1_player_id), n(p.assist2_player_id)].filter(Boolean);
    if (assists.length) parts.push("assists " + assists.join(", "));
    if (n(p.hittee_player_id)) parts.push("on " + n(p.hittee_player_id));
    if (n(p.losing_player_id)) parts.push("vs " + n(p.losing_player_id));
    if (n(p.blocking_player_id)) parts.push("blocked by " + n(p.blocking_player_id));
    if (n(p.drawn_by_player_id)) parts.push("drawn by " + n(p.drawn_by_player_id));
    if (n(p.served_by_player_id)) parts.push("served by " + n(p.served_by_player_id));
    if (n(p.goalie_in_net_id) && (p.event_type === "goal" || p.event_type === "shot-on-goal")) {
      parts.push("goalie " + n(p.goalie_in_net_id));
    }
    return parts.join("; ");
  }

  function eventLabel(p) {
    if (p.event_type === "penalty") {
      var bits = [p.penalty_type, p.penalty_minutes ? p.penalty_minutes + " min" : null].filter(Boolean);
      return bits.length ? "penalty: " + bits.join(", ") : "penalty";
    }
    if (p.shot_type && SHOT_EVENTS.indexOf(p.event_type) >= 0) return p.event_type + " (" + p.shot_type + ")";
    return p.event_type || "";
  }

  // The situation code is [away goalie][away skaters][home skaters][home goalie].
  function skaters(code) {
    return /^\d{4}$/.test(code || "") ? code[1] + "v" + code[2] : "";
  }

  // Timeline rows by period, indexed by second. An event at a second with no
  // row (the period's last second, 20:00), or with nobody on the ice, takes the
  // latest earlier second that has players. Every shift ends at the second of a
  // game-winning overtime goal, so that second's row is empty ("0000").
  function timelineIndex(timeline) {
    var byPeriod = new Map();
    timeline.forEach(function (t) {
      if (!byPeriod.has(t.period)) byPeriod.set(t.period, []);
      byPeriod.get(t.period)[t.seconds_into_period] = t;
    });
    return function (period, second) {
      var rows = byPeriod.get(period);
      if (!rows) return null;
      for (var s = Math.min(second, rows.length - 1); s >= 0; s--) {
        if (rows[s] && rows[s].situation_code !== "0000") return rows[s];
      }
      return null;
    };
  }

  function buildRows(data) {
    var roster = new Map(data.roster.map(function (r) { return [Number(r.player_id), r]; }));
    var at = timelineIndex(data.timeline);
    var away = 0, home = 0;
    return data.plays.map(function (p) {
      if (p.away_score !== null && p.away_score !== undefined) away = p.away_score;
      if (p.home_score !== null && p.home_score !== undefined) home = p.home_score;
      var t = at(p.period, p.seconds_into_period);
      return {
        period: p.period_type === "REG" ? String(p.period) : (p.period_type || String(p.period)),
        clock: p.time_in_period || "",
        skaters: skaters(p.situation_code),
        situation_code: p.situation_code || "",
        event: eventLabel(p),
        event_type: p.event_type || "",
        team: p.team_abbrev || "",
        players: players(roster, p),
        score: away + "–" + home,
        away_on_ice: t ? onIce(roster, t.away_skater_ids, t.away_goalie_id) : "",
        home_on_ice: t ? onIce(roster, t.home_skater_ids, t.home_goalie_id) : "",
      };
    });
  }

  function keep(row, strength, kind) {
    if (strength === "5v5" && row.situation_code !== "1551") return false;
    if (strength === "other" && row.situation_code === "1551") return false;
    if (kind === "shots") return SHOT_EVENTS.indexOf(row.event_type) >= 0;
    if (kind && kind !== "all") return row.event_type === kind;
    return true;
  }

  window.dash_clientside = Object.assign({}, window.dash_clientside, {
    plays: {
      render: async function (game, strength, kind, base) {
        var m = GAME_RE.exec(String(game || ""));
        if (!m) return [[], "Pick a game to see its plays."];
        try {
          var data = await loadGame(base, Number(game), m[1]);
          if (!data.plays.length) return [[], "No plays found for this game."];
          var all = buildRows(data);
          var shown = all.filter(function (r) { return keep(r, strength, kind); });
          return [shown, shown.length + " of " + all.length + " events."];
        } catch (err) {
          console.error("plays:", err);
          return [[], "The plays couldn't be loaded. Try again in a few minutes."];
        }
      },
    },
  });
})();
