import { describe, expect, it, vi } from 'vitest';
import {
  fetchClusterTelemetry,
  mapPrometheusAlerts,
  normalizePrometheusUrl,
  parsePrometheusScalar,
} from './prometheus';

describe('prometheus client utilities', () => {
  it('normalizes valid http/https URLs and rejects invalid schemes', () => {
    expect(normalizePrometheusUrl('https://prom.example.org///')).toBe('https://prom.example.org');
    expect(normalizePrometheusUrl('  http://localhost:9090/ ')).toBe('http://localhost:9090');
    expect(normalizePrometheusUrl('ftp://prom.example.org')).toBe('');
    expect(normalizePrometheusUrl('not-a-url')).toBe('');
    expect(normalizePrometheusUrl('')).toBe('');
  });

  it('extracts finite scalar values from Prometheus vector responses', () => {
    expect(
      parsePrometheusScalar({
        status: 'success',
        data: { result: [{ value: [1734864000, '82.4'] }] },
      })
    ).toBeCloseTo(82.4);

    expect(parsePrometheusScalar({ status: 'success', data: { result: [] } })).toBeNull();
    expect(
      parsePrometheusScalar({
        status: 'success',
        data: { result: [{ value: [1734864000, 'NaN'] }] },
      })
    ).toBeNull();
  });

  it('maps firing Prometheus alerts and ignores inactive entries', () => {
    const mapped = mapPrometheusAlerts({
      status: 'success',
      data: {
        alerts: [
          {
            state: 'firing',
            labels: { alertname: 'GPUMemoryHigh', severity: 'warning' },
            annotations: { description: 'GPU memory above 90%' },
          },
          {
            state: 'inactive',
            labels: { alertname: 'ResolvedAlert', severity: 'info' },
            annotations: { description: 'Old alert' },
          },
        ],
      },
    });

    expect(mapped).toHaveLength(1);
    expect(mapped[0].title).toBe('GPUMemoryHigh');
    expect(mapped[0].severity).toBe('warning');
  });

  it('falls back cleanly to sample telemetry when no endpoint is configured', async () => {
    const result = await fetchClusterTelemetry('');
    expect(result.mode).toBe('sample');
    expect(result.error).toBeNull();
    expect(result.data.models.length).toBeGreaterThan(0);
  });

  it('returns live telemetry when Prometheus API responds successfully', async () => {
    const mockFetch = vi.fn(async (url) => {
      if (url.includes('/api/v1/alerts')) {
        return {
          ok: true,
          json: async () => ({
            status: 'success',
            data: {
              alerts: [
                {
                  state: 'firing',
                  labels: { alertname: 'ModelServiceDown', severity: 'critical' },
                  annotations: { description: 'llama-7b unreachable' },
                },
              ],
            },
          }),
        };
      }
      return {
        ok: true,
        json: async () => ({
          status: 'success',
          data: { result: [{ value: [1734864000, '64.2'] }] },
        }),
      };
    });

    const result = await fetchClusterTelemetry('https://prometheus.internal', mockFetch);
    expect(result.mode).toBe('live');
    expect(result.error).toBeNull();
    expect(result.data.summary.gpuUtilizationPercent).toBe(64);
    expect(result.data.alerts[0].title).toBe('ModelServiceDown');
  });

  it('surfaces error and falls back to sample data when Prometheus request fails', async () => {
    const failingFetch = vi.fn(async () => ({ ok: false, status: 503 }));
    const result = await fetchClusterTelemetry('https://prometheus.internal', failingFetch);
    expect(result.mode).toBe('sample');
    expect(result.error).toContain('HTTP 503');
  });
});
