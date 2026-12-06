import assert from 'node:assert/strict';
import { spawn } from 'node:child_process';
import { createServer } from 'node:http';
import { once } from 'node:events';
import { mkdtemp, readFile, rm, writeFile } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';

const folder = fileURLToPath(new URL('.', import.meta.url));
const executable = process.argv[2];
assert(executable, 'Pass the path to the installed UseArazzo executable as the first argument');

const taskId = '12345678-1111-4111-8111-123456789abc';
const timestamp = '2026-12-06T00:00:00Z';
const stableKey = 'arazzo-fixture-001';
const calls = [];
let polls = 0;

function reply(response, code, payload) {
  response.writeHead(code, { 'Content-Type': 'application/json' });
  response.end(JSON.stringify(payload));
}

function task(status) {
  return {
    id: taskId,
    status,
    outputs: status === 'succeeded' ? ['https://fixture.invalid/sample.mp4'] : [],
    error_code: null,
    created_at: timestamp,
    updated_at: timestamp,
  };
}

const server = createServer(async (request, response) => {
  calls.push([request.method, request.url]);

  if (request.method === 'POST' && request.url === '/v1/tasks') {
    let payload = '';
    for await (const chunk of request) payload += chunk;
    const input = JSON.parse(payload);
    if (request.headers['idempotency-key'] !== stableKey || input.model !== 'wan-3-0'
        || input.operation !== 'text-to-video' || input.input.duration !== 5) {
      return reply(response, 400, { error: 'unexpected_fixture_input' });
    }
    return reply(response, 202, task('queued'));
  }

  if (request.method === 'GET' && request.url === `/v1/tasks/${taskId}`) {
    polls += 1;
    return reply(response, 200, task(polls === 1 ? 'needs_review' : 'succeeded'));
  }

  return reply(response, 404, { error: 'unknown_fixture_route' });
});

async function run(workflowId, inputs, serverUrl) {
  const child = spawn(executable, [
    '--no-banner', '--no-color', 'run-workflow', '--no-js-config',
    '--workflow-id', workflowId, '--inputs', JSON.stringify(inputs), '--server', serverUrl,
    '--timeout', '10000', '--max-steps', '3', '--json', 'task-recovery.arazzo.yaml',
  ], { cwd: folder, stdio: ['ignore', 'pipe', 'pipe'] });
  let stdout = '';
  let stderr = '';
  child.stdout.setEncoding('utf8').on('data', chunk => stdout += chunk);
  child.stderr.setEncoding('utf8').on('data', chunk => stderr += chunk);
  const [status] = await once(child, 'close');
  assert.equal(status, 0, stderr + '\n' + stdout);
  return JSON.parse(stdout);
}

server.listen(0, '127.0.0.1');
await once(server, 'listening');
const serverUrl = `http://127.0.0.1:${server.address().port}`;
const scratch = await mkdtemp(join(tmpdir(), 'giky-arazzo-'));
try {
  const submitted = await run('submitFixtureTask', { idempotencyKey: stableKey }, serverUrl);
  const persistenceFile = join(scratch, 'job.json');
  assert.equal(submitted.outputs.taskId, taskId);
  await writeFile(persistenceFile, JSON.stringify({ taskId: submitted.outputs.taskId }));

  const recovered = await run('recoverFixtureTask', JSON.parse(await readFile(persistenceFile, 'utf8')), serverUrl);
  assert.equal(recovered.outputs.taskId, taskId);
  assert.equal(recovered.outputs.taskStatus, 'succeeded');
  assert.deepEqual(calls, [
    ['POST', '/v1/tasks'],
    ['GET', `/v1/tasks/${taskId}`],
    ['GET', `/v1/tasks/${taskId}`],
  ]);
  console.log(JSON.stringify({ synthetic: true, submitted, recovered, calls }, null, 2));
} finally {
  await rm(scratch, { recursive: true, force: true });
  await new Promise((resolve, reject) => server.close(error => error ? reject(error) : resolve()));
}
