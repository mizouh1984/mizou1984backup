/**
 * Cloudflare Worker + R2 Vault for mizou1984backup & E2Store (0H Cloud Restore)
 * Zero GitHub Tokens exposed in Enigma2 receivers.
 * Bindings in wrangler.toml:
 *   - R2 Bucket: BACKUP_BUCKET -> stores backups/{device_id}/latest.enc
 *   - Optional KV Namespace: BACKUP_KV (fallback for small archives < 24 MB)
 */

function sanitizeDeviceId(rawId) {
  if (!rawId) return '';
  return String(rawId).trim().replace(/[^a-zA-Z0-9_-]/g, '').slice(0, 64);
}

function jsonResponse(payload, status) {
  return new Response(JSON.stringify(payload, null, 2), {
    status: status || 200,
    headers: {
      'Content-Type': 'application/json; charset=utf-8',
      'Access-Control-Allow-Origin': '*',
      'Access-Control-Allow-Headers': 'Content-Type, X-Device-ID, X-Archive-Name, X-Archive-Format, X-Plugin-Version, X-Image-Info',
      'Access-Control-Allow-Methods': 'GET, POST, PUT, OPTIONS',
    },
  });
}

export default {
  async fetch(request, env) {
    const url = new URL(request.url);

    if (request.method === 'OPTIONS') {
      return jsonResponse({ ok: true }, 204);
    }

    const deviceId = sanitizeDeviceId(request.headers.get('X-Device-ID'));
    if (!deviceId || deviceId.length < 6) {
      return jsonResponse({ ok: false, error: 'Missing or invalid X-Device-ID header' }, 400);
    }

    const encKey = 'backups/' + deviceId + '/latest.enc';
    const metaKey = 'backups/' + deviceId + '/meta.json';

    // 1. Upload Encrypted Backup (POST /upload or PUT /upload)
    if ((request.method === 'POST' || request.method === 'PUT') && (url.pathname === '/upload' || url.pathname === '/')) {
      const data = await request.arrayBuffer();
      if (!data || data.byteLength < 16) {
        return jsonResponse({ ok: false, error: 'Empty encrypted payload' }, 400);
      }

      const meta = {
        device_id: deviceId,
        key: encKey,
        archive_name: request.headers.get('X-Archive-Name') || 'latest_smart_backup.tar.gz',
        format: request.headers.get('X-Archive-Format') || 'tar.gz',
        plugin_version: request.headers.get('X-Plugin-Version') || '1.3.6',
        image_info: request.headers.get('X-Image-Info') || 'Enigma2',
        size_bytes: data.byteLength,
        size_kb: Math.max(1, Math.round(data.byteLength / 1024)),
        uploaded_at: new Date().toISOString().replace('T', ' ').slice(0, 19),
      };

      if (env.BACKUP_BUCKET) {
        await env.BACKUP_BUCKET.put(encKey, data, {
          httpMetadata: { contentType: 'application/octet-stream' },
          customMetadata: {
            archive_name: meta.archive_name,
            format: meta.format,
            image_info: meta.image_info,
            uploaded_at: meta.uploaded_at,
          },
        });
        await env.BACKUP_BUCKET.put(metaKey, JSON.stringify(meta), {
          httpMetadata: { contentType: 'application/json' },
        });
        return jsonResponse({ ok: true, storage: 'r2', ...meta }, 200);
      }

      if (env.BACKUP_KV && data.byteLength <= 24 * 1024 * 1024) {
        await env.BACKUP_KV.put(encKey, data);
        await env.BACKUP_KV.put(metaKey, JSON.stringify(meta));
        return jsonResponse({ ok: true, storage: 'kv', ...meta }, 200);
      }

      return jsonResponse({ ok: false, error: 'Configure R2 binding BACKUP_BUCKET in wrangler.toml' }, 500);
    }

    // 2. Check Cloud Backup by X-Device-ID (GET /check)
    if (request.method === 'GET' && url.pathname === '/check') {
      if (env.BACKUP_BUCKET) {
        const metaObj = await env.BACKUP_BUCKET.get(metaKey);
        if (metaObj) {
          const meta = await metaObj.json();
          return jsonResponse({ ok: true, found: true, storage: 'r2', ...meta }, 200);
        }
        const headObj = await env.BACKUP_BUCKET.head(encKey);
        if (headObj) {
          return jsonResponse({
            ok: true,
            found: true,
            storage: 'r2',
            key: encKey,
            size_bytes: headObj.size,
            size_kb: Math.max(1, Math.round(headObj.size / 1024)),
            format: (headObj.customMetadata && headObj.customMetadata.format) || 'tar.gz',
            archive_name: (headObj.customMetadata && headObj.customMetadata.archive_name) || 'latest.enc',
            image_info: (headObj.customMetadata && headObj.customMetadata.image_info) || 'Enigma2',
            uploaded_at: (headObj.customMetadata && headObj.customMetadata.uploaded_at) || '',
          }, 200);
        }
        return jsonResponse({ ok: true, found: false, key: encKey }, 404);
      }

      if (env.BACKUP_KV) {
        const metaRaw = await env.BACKUP_KV.get(metaKey);
        if (metaRaw) {
          return jsonResponse({ ok: true, found: true, storage: 'kv', ...JSON.parse(metaRaw) }, 200);
        }
      }
      return jsonResponse({ ok: true, found: false, key: encKey }, 404);
    }

    // 3. Download Encrypted Archive (GET /download)
    if (request.method === 'GET' && url.pathname === '/download') {
      if (env.BACKUP_BUCKET) {
        const obj = await env.BACKUP_BUCKET.get(encKey);
        if (!obj) return jsonResponse({ ok: false, error: 'Backup not found in R2' }, 404);
        return new Response(obj.body, {
          status: 200,
          headers: {
            'Content-Type': 'application/octet-stream',
            'X-Device-ID': deviceId,
            'X-R2-Key': encKey,
          },
        });
      }

      if (env.BACKUP_KV) {
        const buf = await env.BACKUP_KV.get(encKey, 'arrayBuffer');
        if (!buf) return jsonResponse({ ok: false, error: 'Backup not found in KV' }, 404);
        return new Response(buf, {
          status: 200,
          headers: { 'Content-Type': 'application/octet-stream', 'X-Device-ID': deviceId },
        });
      }

      return jsonResponse({ ok: false, error: 'No storage binding configured' }, 500);
    }

    return jsonResponse({ ok: true, service: 'mizou1984-cloud-vault', version: '1.3.6' }, 200);
  },
};
