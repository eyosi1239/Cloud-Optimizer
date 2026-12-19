import http from 'k6/http';
import { check } from 'k6';

export const options = {
  vus: 1,
  iterations: 1,
  thresholds: { checks: ['rate==1'] },
};

export default function () {
  const baseUrl = __ENV.BASE_URL || 'http://127.0.0.1:8080';
  const response = http.get(baseUrl + '/health', { timeout: '5s' });
  check(response, {
    'workload is healthy': (r) => r.status === 200 && r.json('status') === 'ok',
  });
}
