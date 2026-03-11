var jsonHeaders = {
  "content-type": "application/json; charset=utf-8",
  "access-control-allow-origin": "*",
  "access-control-allow-methods": "GET,POST,OPTIONS",
  "access-control-allow-headers": "content-type"
};

var MAX_NAME_LENGTH = 16;
var MIN_NAME_LENGTH = 3;
var MAX_SCORE = 999999999;
var MAX_LEADERBOARD_LIMIT = 50;
var MAX_REQUESTS_PER_HOUR = 30;
var DUPLICATE_WINDOW_MS = 60 * 1000;

export default {
  async fetch(request, env) {
    if (request.method === "OPTIONS") {
      return new Response(null, { status: 204, headers: jsonHeaders });
    }

    var url = new URL(request.url);

    try {
      if (request.method === "GET" && url.pathname === "/api/health") {
        return respondJson({ ok: true, service: "slopeprem-leaderboard" });
      }

      if (request.method === "GET" && url.pathname === "/api/leaderboard") {
        return handleGetLeaderboard(url, env);
      }

      if (request.method === "GET" && url.pathname === "/api/player-best") {
        return handleGetPlayerBest(url, env);
      }

      if (request.method === "POST" && url.pathname === "/api/scores") {
        return handlePostScore(request, env);
      }

      return respondJson({ error: "Not found" }, 404);
    } catch (error) {
      return respondJson({ error: "Internal error", detail: String(error && error.message || error) }, 500);
    }
  }
};

async function handleGetLeaderboard(url, env) {
  var limitParam = Number(url.searchParams.get("limit") || 15);
  var limit = clampInteger(limitParam, 1, MAX_LEADERBOARD_LIMIT);
  var result = await env.DB
    .prepare(
      "SELECT name, score, updated_at FROM leaderboard_entries ORDER BY score DESC, updated_at ASC LIMIT ?1"
    )
    .bind(limit)
    .all();

  return respondJson({
    entries: (result.results || []).map(function (row, index) {
      return {
        rank: index + 1,
        name: row.name,
        score: row.score,
        updatedAt: row.updated_at
      };
    })
  });
}

async function handleGetPlayerBest(url, env) {
  var rawName = url.searchParams.get("name") || "";
  var name = normalizeName(rawName);
  if (!name) {
    return respondJson({ error: "Missing or invalid name" }, 400);
  }

  var result = await env.DB
    .prepare(
      "SELECT name, score, updated_at FROM leaderboard_entries WHERE name = ?1"
    )
    .bind(name)
    .first();

  return respondJson({ entry: result || null });
}

async function handlePostScore(request, env) {
  var body = await request.json().catch(function () {
    return null;
  });

  if (!body || typeof body !== "object") {
    return respondJson({ error: "Expected JSON body" }, 400);
  }

  var name = normalizeName(body.name);
  if (!name) {
    return respondJson({ error: "Name must be 3-16 characters using letters, numbers, spaces, dots, dashes, or underscores" }, 400);
  }

  var score = Number(body.score);
  if (!Number.isInteger(score) || score < 0 || score > MAX_SCORE) {
    return respondJson({ error: "Score must be an integer between 0 and " + MAX_SCORE }, 400);
  }

  var fingerprint = typeof body.fingerprint === "string" ? body.fingerprint.slice(0, 64) : null;
  var now = Date.now();
  var bucketStart = Math.floor(now / (60 * 60 * 1000)) * 60 * 60 * 1000;

  var ipHash = await hashValue(request.headers.get("CF-Connecting-IP") || "unknown-ip");
  var uaHash = await hashValue(request.headers.get("user-agent") || "unknown-ua");
  var rateLimitKey = ipHash + ":" + bucketStart;

  await env.DB
    .prepare(
      "INSERT INTO submission_rate_limits (bucket_key, bucket_start, request_count) VALUES (?1, ?2, 1) ON CONFLICT(bucket_key) DO UPDATE SET request_count = request_count + 1"
    )
    .bind(rateLimitKey, bucketStart)
    .run();

  var rateLimitRow = await env.DB
    .prepare(
      "SELECT request_count FROM submission_rate_limits WHERE bucket_key = ?1"
    )
    .bind(rateLimitKey)
    .first();

  if (rateLimitRow && rateLimitRow.request_count > MAX_REQUESTS_PER_HOUR) {
    return respondJson({ error: "Rate limit exceeded" }, 429);
  }

  var duplicateRow = await env.DB
    .prepare(
      "SELECT id FROM score_submissions WHERE name = ?1 AND score = ?2 AND ip_hash = ?3 AND created_at >= ?4 ORDER BY created_at DESC LIMIT 1"
    )
    .bind(name, score, ipHash, now - DUPLICATE_WINDOW_MS)
    .first();

  if (duplicateRow) {
    return respondJson({ accepted: false, duplicate: true });
  }

  var submissionId = crypto.randomUUID();
  await env.DB
    .prepare(
      "INSERT INTO score_submissions (id, name, score, created_at, ip_hash, ua_hash, fingerprint) VALUES (?1, ?2, ?3, ?4, ?5, ?6, ?7)"
    )
    .bind(submissionId, name, score, now, ipHash, uaHash, fingerprint)
    .run();

  var existing = await env.DB
    .prepare(
      "SELECT score FROM leaderboard_entries WHERE name = ?1"
    )
    .bind(name)
    .first();

  var isHighScore = !existing || score > existing.score;

  if (!existing) {
    await env.DB
      .prepare(
        "INSERT INTO leaderboard_entries (name, score, created_at, updated_at, games_played, last_ip_hash, last_ua_hash) VALUES (?1, ?2, ?3, ?4, 1, ?5, ?6)"
      )
      .bind(name, score, now, now, ipHash, uaHash)
      .run();
  } else if (isHighScore) {
    await env.DB
      .prepare(
        "UPDATE leaderboard_entries SET score = ?2, updated_at = ?3, games_played = games_played + 1, last_ip_hash = ?4, last_ua_hash = ?5 WHERE name = ?1"
      )
      .bind(name, score, now, ipHash, uaHash)
      .run();
  } else {
    await env.DB
      .prepare(
        "UPDATE leaderboard_entries SET games_played = games_played + 1, last_ip_hash = ?2, last_ua_hash = ?3 WHERE name = ?1"
      )
      .bind(name, ipHash, uaHash)
      .run();
  }

  return respondJson({
    accepted: true,
    isHighScore: isHighScore,
    storedScore: isHighScore ? score : existing.score
  });
}

function normalizeName(value) {
  if (typeof value !== "string") {
    return "";
  }
  var trimmed = value.replace(/\s+/g, " ").trim();
  if (trimmed.length < MIN_NAME_LENGTH || trimmed.length > MAX_NAME_LENGTH) {
    return "";
  }
  if (!/^[A-Za-z0-9._ -]+$/.test(trimmed)) {
    return "";
  }
  return trimmed;
}

function clampInteger(value, min, max) {
  if (!Number.isFinite(value)) {
    return min;
  }
  return Math.max(min, Math.min(max, Math.floor(value)));
}

async function hashValue(value) {
  var bytes = new TextEncoder().encode(value);
  var digest = await crypto.subtle.digest("SHA-256", bytes);
  return Array.from(new Uint8Array(digest)).map(function (part) {
    return part.toString(16).padStart(2, "0");
  }).join("");
}

function respondJson(payload, status) {
  return new Response(JSON.stringify(payload), {
    status: status || 200,
    headers: jsonHeaders
  });
}