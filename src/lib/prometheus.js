import { SAMPLE_TELEMETRY } from '@/data/sampleTelemetry';

export const PROMQL_QUERIES = {
  avgLatencyMs:
    'histogram_quantile(0.95, sum(rate(model_inference_duration_seconds_bucket[5m])) by (le)) * 1000',
  gpuUtilizationPercent: 'avg(nvidia_gpu_utilization_gpu)',
  activeModels: 'count(up{job=~"llama-models|stable-diffusion"} == 1)',
  totalModels: 'count(up{job=~"llama-models|stable-diffusion"})',
  errorRatePercent:
    '(sum(rate(model_errors_total[5m])) / clamp_min(sum(rate(model_requests_total[5m])), 1)) * 100',
};

export function normalizePrometheusUrl(rawUrl) {
  if (!rawUrl || typeof rawUrl !== 'string') {
    return '';
  }
  const trimmed = rawUrl.trim();
  if (!trimmed) {
    return '';
  }
  try {
    const parsed = new URL(trimmed);
    if (parsed.protocol !== 'http:' && parsed.protocol !== 'https:') {
      return '';
    }
    return parsed.toString().replace(/\/+$/, '');
  } catch {
    return '';
  }
}

export function parsePrometheusScalar(payload) {
  const result = payload?.data?.result;
  if (!Array.isArray(result) || result.length === 0) {
    return null;
  }
  const valuePair = result[0]?.value;
  if (!Array.isArray(valuePair) || valuePair.length < 2) {
    return null;
  }
  const numeric = Number.parseFloat(valuePair[1]);
  return Number.isFinite(numeric) ? numeric : null;
}

export function mapPrometheusAlerts(payload) {
  const alerts = payload?.data?.alerts;
  if (!Array.isArray(alerts)) {
    return [];
  }

  return alerts
    .filter((alert) => alert.state === 'firing' || alert.state === 'pending')
    .map((alert, idx) => ({
      id: `${alert.labels?.alertname || 'alert'}-${idx}`,
      severity: alert.labels?.severity || 'warning',
      title: alert.labels?.alertname || 'Unnamed Alert',
      description:
        alert.annotations?.description ||
        alert.annotations?.summary ||
        `Alert active in state: ${alert.state}`,
      time: alert.activeAt ? new Date(alert.activeAt).toLocaleTimeString() : 'active',
    }));
}

export async function queryInstant(baseUrl, promql, fetchImpl = fetch) {
  const endpoint = `${baseUrl}/api/v1/query?query=${encodeURIComponent(promql)}`;
  const response = await fetchImpl(endpoint, {
    headers: { Accept: 'application/json' },
  });
  if (!response.ok) {
    throw new Error(`Prometheus returned HTTP ${response.status}`);
  }
  const json = await response.json();
  if (json.status !== 'success') {
    throw new Error(json.error || 'Prometheus query failed');
  }
  return json;
}

export async function queryAlerts(baseUrl, fetchImpl = fetch) {
  const endpoint = `${baseUrl}/api/v1/alerts`;
  const response = await fetchImpl(endpoint, {
    headers: { Accept: 'application/json' },
  });
  if (!response.ok) {
    throw new Error(`Prometheus alerts endpoint returned HTTP ${response.status}`);
  }
  const json = await response.json();
  if (json.status !== 'success') {
    throw new Error(json.error || 'Prometheus alerts query failed');
  }
  return mapPrometheusAlerts(json);
}

export async function fetchClusterTelemetry(rawPrometheusUrl, fetchImpl = fetch) {
  const baseUrl = normalizePrometheusUrl(rawPrometheusUrl);
  if (!baseUrl) {
    return {
      mode: 'sample',
      endpoint: '',
      error: null,
      lastUpdated: new Date().toISOString(),
      data: SAMPLE_TELEMETRY,
    };
  }

  try {
    const [latencyRes, gpuRes, activeRes, totalRes, errorRateRes, liveAlerts] =
      await Promise.all([
        queryInstant(baseUrl, PROMQL_QUERIES.avgLatencyMs, fetchImpl),
        queryInstant(baseUrl, PROMQL_QUERIES.gpuUtilizationPercent, fetchImpl),
        queryInstant(baseUrl, PROMQL_QUERIES.activeModels, fetchImpl),
        queryInstant(baseUrl, PROMQL_QUERIES.totalModels, fetchImpl),
        queryInstant(baseUrl, PROMQL_QUERIES.errorRatePercent, fetchImpl),
        queryAlerts(baseUrl, fetchImpl).catch(() => []),
      ]);

    const avgLatencyMs = parsePrometheusScalar(latencyRes);
    const gpuUtilizationPercent = parsePrometheusScalar(gpuRes);
    const activeModels = parsePrometheusScalar(activeRes);
    const totalModels = parsePrometheusScalar(totalRes);
    const errorRatePercent = parsePrometheusScalar(errorRateRes);

    return {
      mode: 'live',
      endpoint: baseUrl,
      error: null,
      lastUpdated: new Date().toISOString(),
      data: {
        ...SAMPLE_TELEMETRY,
        summary: {
          ...SAMPLE_TELEMETRY.summary,
          avgLatencyMs:
            avgLatencyMs !== null ? Math.round(avgLatencyMs) : SAMPLE_TELEMETRY.summary.avgLatencyMs,
          gpuUtilizationPercent:
            gpuUtilizationPercent !== null
              ? Math.round(gpuUtilizationPercent)
              : SAMPLE_TELEMETRY.summary.gpuUtilizationPercent,
          activeModels:
            activeModels !== null ? Math.round(activeModels) : SAMPLE_TELEMETRY.summary.activeModels,
          totalModels:
            totalModels !== null ? Math.round(totalModels) : SAMPLE_TELEMETRY.summary.totalModels,
          errorRatePercent:
            errorRatePercent !== null
              ? Number(errorRatePercent.toFixed(2))
              : SAMPLE_TELEMETRY.summary.errorRatePercent,
        },
        alerts: liveAlerts.length > 0 ? liveAlerts : SAMPLE_TELEMETRY.alerts,
      },
    };
  } catch (err) {
    return {
      mode: 'sample',
      endpoint: baseUrl,
      error: err instanceof Error ? err.message : 'Unable to reach Prometheus endpoint',
      lastUpdated: new Date().toISOString(),
      data: SAMPLE_TELEMETRY,
    };
  }
}
