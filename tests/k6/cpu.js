import http from 'k6/http';
import { check } from 'k6';
import { Counter, Rate, Trend } from 'k6/metrics';

const plan = JSON.parse(open('./cpu.json'));
const profile = plan.profiles[__ENV.PROFILE || 'steady'];
const started = new Counter('requests_started');
const wrong = new Counter('wrong_answers');
const failures = new Rate('request_failures');
const latency = new Trend('successful_latency', true);
const expected = JSON.stringify(plan.expected);

export const options = {
  scenarios: {
    cpu: {
      executor: 'constant-arrival-rate',
      rate: profile.rate,
      timeUnit: '1s',
      duration: profile.seconds + 's',
      preAllocatedVUs: profile.vus || plan.vus,
      gracefulStop: '10s',
    },
  },
  thresholds: {
    successful_latency: ['p(95)<' + plan.p95Ms],
    request_failures: ['rate<' + plan.maxFailureRate],
    wrong_answers: ['count==0'],
    dropped_iterations: ['count==0'],
    checks: ['rate>0'],
  },
};

export default function () {
  started.add(1);
  const res = http.get(__ENV.BASE_URL + '/cpu', { timeout: '5s', redirects: 0 });
  const ok = res.status === 200;
  const correct = ok && res.body.trim() === expected;
  check(res, { 'HTTP 200 with expected top ten': () => correct });
  failures.add(!ok);
  wrong.add(ok && !correct ? 1 : 0);
  if (correct) latency.add(res.timings.duration);
}

export function handleSummary(data) {
  const values = {};
  for (const [name, metric] of Object.entries(data.metrics)) values[name] = metric.values;
  return { stdout: JSON.stringify(values, null, 2) + '\n' };
}
