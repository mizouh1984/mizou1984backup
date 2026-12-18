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

    // يقبل معرّف الجهاز سواء من الـ Header أو من معامل الرابط (?device_id=...)
    const rawId =
      request.headers.get('X-Device-ID') ||
      request.headers.get('x-device-id') ||
      url.searchParams.get('device_id') ||
      '';
    const deviceId = sanitizeDeviceId(rawId);

    if (!deviceId || deviceId.length < 4) {
      return jsonResponse({ ok: false, error: 'Missing or invalid X-Device-ID' }, 400);
    }

    // يدعم الربطين VAULT_BUCKET و BACKUP_BUCKET معاً
    const bucket = env.VAULT_BUCKET || env.BACKUP_BUCKET;
    const encKey = 'backups/' + deviceId + '/latest.enc';
    const metaKey = 'backups/' + deviceId + '/meta.json';

    // 1. رفع النسخة المشفرة (POST /upload أو PUT /upload)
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

      if (bucket) {
        await bucket.put(encKey, data, {
          httpMetadata: { contentType: 'application/octet-stream' },
          customMetadata: {
            archive_name: meta.archive_name,
            format: meta.format,
            image_info: meta.image_info,
            uploaded_at: meta.uploaded_at,
          },
        });
        await bucket.put(metaKey, JSON.stringify(meta), {
          httpMetadata: { contentType: 'application/json' },
        });
        return jsonResponse({ ok: true, storage: 'r2', ...meta }, 200);
      }

      return jsonResponse({ ok: false, error: 'R2 binding (VAULT_BUCKET / BACKUP_BUCKET) not configured' }, 500);
    }

    // 2. فحص وجود نسخة سحابية (GET /check)
    if (request.method === 'GET' && url.pathname === '/check') {
      if (bucket) {
        const metaObj = await bucket.get(metaKey);
        if (metaObj) {
          const meta = await metaObj.json();
          return jsonResponse({ ok: true, found: true, storage: 'r2', ...meta }, 200);
        }
        const headObj = await bucket.head(encKey);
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

      return jsonResponse({ ok: false, error: 'R2 binding not configured' }, 500);
    }

    // 3. تحميل النسخة المشفرة (GET /download)
    if (request.method === 'GET' && url.pathname === '/download') {
      if (bucket) {
        const obj = await bucket.get(encKey);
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

      return jsonResponse({ ok: false, error: 'No storage binding configured' }, 500);
    }

    return jsonResponse({ ok: true, service: 'e2store-vault-api', version: '1.3.6' }, 200);
  },
};
