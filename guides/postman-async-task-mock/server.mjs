import { createServer } from 'node:http';
import { randomUUID } from 'node:crypto';

const ALLOWED_KEY = /^[A-Za-z0-9._:-]{8,128}$/;
const demoToken = 'local-demo-token';
const requests = new Map();
const tasks = new Map();

function response(res, status, value) {
  res.writeHead(status, { 'Content-Type': 'application/json; charset=utf-8' });
  res.end(JSON.stringify(value));
}

function failure(res, status, code) {
  return response(res, status, { mock: true, error: { code } });
}

const server = createServer(async (req, res) => {
  if (req.headers.authorization !== `Bearer ${demoToken}`) {
    return failure(res, 401, 'mock_unauthorized');
  }

  if (req.method === 'POST' && req.url === '/v1/tasks') {
    const key = req.headers['idempotency-key'];
    if (typeof key !== 'string' || !ALLOWED_KEY.test(key)) {
      return failure(res, 400, 'mock_invalid_idempotency_key');
    }

    let body = '';
    for await (const chunk of req) {
      body += chunk;
      if (body.length > 4096) return failure(res, 413, 'mock_payload_too_large');
    }

    if (requests.has(key)) {
      const prior = requests.get(key);
      if (prior.body !== body) return failure(res, 409, 'mock_idempotency_conflict');
      return response(res, 202, prior.task);
    }

    let input;
    try {
      input = JSON.parse(body);
    } catch {
      return failure(res, 400, 'mock_invalid_json');
    }
    if (input?.model !== 'demo-paper-sailboat' || input?.operation !== 'text-to-video') {
      return failure(res, 422, 'mock_unsupported_demo_model');
    }

    const timestamp = new Date().toISOString();
    const task = {
      mock: true,
      id: randomUUID(),
      status: 'queued',
      outputs: [],
      billed_usd: null,
      error_code: null,
      created_at: timestamp,
      updated_at: timestamp,
    };
    requests.set(key, { body, task });
    tasks.set(task.id, task);
    return response(res, 202, task);
  }

  const taskMatch = req.method === 'GET' && /^\/v1\/tasks\/([a-f0-9-]+)$/.exec(req.url);
  if (taskMatch) {
    const task = tasks.get(taskMatch[1]);
    if (!task) return failure(res, 404, 'mock_task_not_found');
    return response(res, 200, {
      ...task,
      status: 'needs_review',
      updated_at: new Date().toISOString(),
    });
  }

  return failure(res, 404, 'mock_route_not_found');
});

const port = process.argv[2] === undefined ? 0 : Number(process.argv[2]);
if (!Number.isInteger(port) || port < 0 || port > 65535) throw new Error('Invalid port');
server.listen(port, '127.0.0.1', () => console.log(`http://127.0.0.1:${server.address().port}`));
