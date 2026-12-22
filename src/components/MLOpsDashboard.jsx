import { useCallback, useEffect, useMemo, useState } from 'react';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs';
import { Progress } from '@/components/ui/progress';
import { Alert, AlertDescription, AlertTitle } from '@/components/ui/alert';
import {
  AlertTriangle,
  CheckCircle,
  Clock,
  Cpu,
  Database,
  DollarSign,
  GitBranch,
  RefreshCw,
  Server,
  Zap,
} from 'lucide-react';
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Line,
  LineChart,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { SAMPLE_TELEMETRY } from '@/data/sampleTelemetry';
import { fetchClusterTelemetry } from '@/lib/prometheus';

const DEFAULT_PROMETHEUS_URL = import.meta.env?.VITE_PROMETHEUS_URL || '';

function formatLatency(latencyMs) {
  return latencyMs >= 1000 ? `${(latencyMs / 1000).toFixed(1)}s` : `${latencyMs}ms`;
}

function getStatusIcon(status) {
  switch (status) {
    case 'healthy':
      return <CheckCircle className="h-4 w-4 text-green-600" />;
    case 'warning':
      return <AlertTriangle className="h-4 w-4 text-amber-500" />;
    case 'critical':
    case 'error':
      return <AlertTriangle className="h-4 w-4 text-red-600" />;
    default:
      return <Clock className="h-4 w-4 text-slate-500" />;
  }
}

function getStatusBadge(status) {
  const variants = {
    healthy: 'default',
    warning: 'secondary',
    critical: 'destructive',
    error: 'destructive',
  };
  return <Badge variant={variants[status] || 'outline'}>{status}</Badge>;
}

const MLOpsDashboard = ({ initialPrometheusUrl = DEFAULT_PROMETHEUS_URL }) => {
  const [activeTab, setActiveTab] = useState('overview');
  const [prometheusInput, setPrometheusInput] = useState(initialPrometheusUrl);
  const [activePrometheusUrl, setActivePrometheusUrl] = useState(initialPrometheusUrl);
  const [telemetry, setTelemetry] = useState({
    mode: 'sample',
    endpoint: initialPrometheusUrl,
    error: null,
    lastUpdated: null,
    data: SAMPLE_TELEMETRY,
  });
  const [isLoading, setIsLoading] = useState(false);
  const [modelQuery, setModelQuery] = useState('');
  const [selectedModel, setSelectedModel] = useState(null);

  const loadTelemetry = useCallback(async (urlToQuery) => {
    setIsLoading(true);
    try {
      const result = await fetchClusterTelemetry(urlToQuery);
      setTelemetry(result);
    } finally {
      setIsLoading(false);
    }
  }, []);

  useEffect(() => {
    loadTelemetry(activePrometheusUrl);
  }, [activePrometheusUrl, loadTelemetry]);

  const handleConnect = (event) => {
    event.preventDefault();
    setActivePrometheusUrl(prometheusInput.trim());
  };

  const { summary, performanceSeries, modelDistribution, deploymentHistory, alerts, models, nodes } =
    telemetry.data;

  const filteredModels = useMemo(() => {
    const q = modelQuery.trim().toLowerCase();
    if (!q) return models;
    return models.filter(
      (model) =>
        model.displayName.toLowerCase().includes(q) ||
        model.name.toLowerCase().includes(q) ||
        model.status.toLowerCase().includes(q)
    );
  }, [models, modelQuery]);

  return (
    <div className="min-h-screen bg-slate-50 p-6">
      <div className="max-w-7xl mx-auto space-y-6">
        {/* Header & Telemetry Source Controls */}
        <div className="flex flex-col lg:flex-row lg:items-center lg:justify-between gap-4">
          <div>
            <div className="flex items-center gap-3">
              <h1 className="text-3xl font-bold text-slate-900">OpenShift MLOps Dashboard</h1>
              <Badge variant={telemetry.mode === 'live' ? 'default' : 'secondary'}>
                {telemetry.mode === 'live' ? 'Live Prometheus' : 'Sample Telemetry'}
              </Badge>
            </div>
            <p className="text-slate-600 mt-1">
              AI model inference telemetry, GPU utilization, and OpenShift cluster health
            </p>
          </div>

          <form onSubmit={handleConnect} className="flex flex-wrap items-center gap-2">
            <label htmlFor="prometheus-url" className="sr-only">
              Prometheus Endpoint URL
            </label>
            <input
              id="prometheus-url"
              type="url"
              value={prometheusInput}
              onChange={(event) => setPrometheusInput(event.target.value)}
              placeholder="https://prometheus.cluster.local"
              className="h-9 w-64 rounded-md border border-input bg-white px-3 text-sm text-slate-900 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
            />
            <Button type="submit" size="sm" variant="outline">
              Connect
            </Button>
            <Button
              type="button"
              size="sm"
              onClick={() => loadTelemetry(activePrometheusUrl)}
              disabled={isLoading}
            >
              <RefreshCw className={`h-4 w-4 mr-1.5 ${isLoading ? 'animate-spin' : ''}`} />
              Refresh
            </Button>
          </form>
        </div>

        {telemetry.error && (
          <Alert variant="destructive">
            <AlertTitle>Prometheus unreachable — showing sample telemetry</AlertTitle>
            <AlertDescription>
              Could not fetch metrics from {telemetry.endpoint}: {telemetry.error}
            </AlertDescription>
          </Alert>
        )}

        {/* Quick Stats */}
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6">
          <Card>
            <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
              <CardTitle className="text-sm font-medium">Active Models</CardTitle>
              <Server className="h-4 w-4 text-muted-foreground" />
            </CardHeader>
            <CardContent>
              <div className="text-2xl font-bold">
                {summary.activeModels}/{summary.totalModels}
              </div>
              <p className="text-xs text-muted-foreground">
                Error rate: {summary.errorRatePercent}%
              </p>
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
              <CardTitle className="text-sm font-medium">P95 Latency</CardTitle>
              <Zap className="h-4 w-4 text-muted-foreground" />
            </CardHeader>
            <CardContent>
              <div className="text-2xl font-bold">{summary.avgLatencyMs}ms</div>
              <p className="text-xs text-muted-foreground">5-minute rolling window</p>
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
              <CardTitle className="text-sm font-medium">GPU Utilization</CardTitle>
              <Cpu className="h-4 w-4 text-muted-foreground" />
            </CardHeader>
            <CardContent>
              <div className="text-2xl font-bold">{summary.gpuUtilizationPercent}%</div>
              <Progress value={summary.gpuUtilizationPercent} className="mt-2" />
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
              <CardTitle className="text-sm font-medium">Est. Cost / Hour</CardTitle>
              <DollarSign className="h-4 w-4 text-muted-foreground" />
            </CardHeader>
            <CardContent>
              <div className="text-2xl font-bold">${summary.estimatedHourlyCostUsd.toFixed(2)}</div>
              <p className="text-xs text-muted-foreground">GPU worker pool estimate</p>
            </CardContent>
          </Card>
        </div>

        <Tabs value={activeTab} onValueChange={setActiveTab} className="space-y-6">
          <TabsList className="grid w-full grid-cols-2 sm:grid-cols-5">
            <TabsTrigger value="overview">Overview</TabsTrigger>
            <TabsTrigger value="models">Models</TabsTrigger>
            <TabsTrigger value="performance">Performance</TabsTrigger>
            <TabsTrigger value="deployments">Deployments</TabsTrigger>
            <TabsTrigger value="infrastructure">Infrastructure</TabsTrigger>
          </TabsList>

          <TabsContent value="overview" className="space-y-6">
            <Card>
              <CardHeader>
                <CardTitle className="flex items-center gap-2 text-lg">
                  <AlertTriangle className="h-5 w-5" />
                  Cluster Alerts
                </CardTitle>
              </CardHeader>
              <CardContent className="space-y-3">
                {alerts.map((alert) => (
                  <Alert
                    key={alert.id}
                    variant={
                      alert.severity === 'critical' || alert.severity === 'error'
                        ? 'destructive'
                        : 'default'
                    }
                  >
                    <AlertTitle className="text-sm">{alert.title}</AlertTitle>
                    <AlertDescription className="text-xs">
                      {alert.description} • {alert.time}
                    </AlertDescription>
                  </Alert>
                ))}
              </CardContent>
            </Card>

            <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
              <Card>
                <CardHeader>
                  <CardTitle className="text-lg">Performance Metrics</CardTitle>
                  <CardDescription>24-hour latency and throughput profile</CardDescription>
                </CardHeader>
                <CardContent>
                  <ResponsiveContainer width="100%" height={300}>
                    <LineChart data={performanceSeries}>
                      <CartesianGrid strokeDasharray="3 3" />
                      <XAxis dataKey="time" />
                      <YAxis />
                      <Tooltip />
                      <Line type="monotone" dataKey="latency" stroke="#2563eb" name="Latency (ms)" />
                      <Line
                        type="monotone"
                        dataKey="throughput"
                        stroke="#10b981"
                        name="Throughput (req/min)"
                      />
                    </LineChart>
                  </ResponsiveContainer>
                </CardContent>
              </Card>

              <Card>
                <CardHeader>
                  <CardTitle className="text-lg">Model Traffic Share</CardTitle>
                  <CardDescription>Request share across deployed endpoints</CardDescription>
                </CardHeader>
                <CardContent>
                  <ResponsiveContainer width="100%" height={300}>
                    <PieChart>
                      <Pie
                        data={modelDistribution}
                        cx="50%"
                        cy="50%"
                        outerRadius={80}
                        dataKey="value"
                        label={({ name, value }) => `${name}: ${value}%`}
                      >
                        {modelDistribution.map((entry) => (
                          <Cell key={entry.name} fill={entry.color} />
                        ))}
                      </Pie>
                      <Tooltip />
                    </PieChart>
                  </ResponsiveContainer>
                </CardContent>
              </Card>
            </div>
          </TabsContent>

          <TabsContent value="models" className="space-y-6">
            <Card>
              <CardHeader>
                <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
                  <CardTitle className="flex items-center gap-2 text-lg">
                    <Database className="h-5 w-5" />
                    Deployed Models ({filteredModels.length})
                  </CardTitle>
                  <input
                    type="search"
                    aria-label="Filter models"
                    value={modelQuery}
                    onChange={(event) => setModelQuery(event.target.value)}
                    placeholder="Filter by model or status..."
                    className="h-9 w-full sm:w-64 rounded-md border border-input bg-white px-3 text-sm text-slate-900"
                  />
                </div>
              </CardHeader>
              <CardContent className="space-y-4">
                {filteredModels.map((model) => (
                  <div
                    key={model.name}
                    className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 p-4 border rounded-lg bg-white"
                  >
                    <div className="flex items-center gap-4">
                      {getStatusIcon(model.status)}
                      <div>
                        <h3 className="font-semibold text-slate-900">{model.displayName}</h3>
                        <div className="flex flex-wrap items-center gap-4 text-sm text-slate-600 mt-1">
                          <span>Replicas: {model.replicas}</span>
                          <span>Latency: {formatLatency(model.latencyMs)}</span>
                          <span>Requests: {model.requestsPerMin}</span>
                          <span>Precision: {model.precision}</span>
                        </div>
                      </div>
                    </div>
                    <div className="flex items-center gap-3">
                      <div className="text-right">
                        <div className="text-sm font-medium">GPU: {model.gpuUsagePercent}%</div>
                        {getStatusBadge(model.status)}
                      </div>
                      <Button
                        variant="outline"
                        size="sm"
                        onClick={() =>
                          setSelectedModel(selectedModel?.name === model.name ? null : model)
                        }
                      >
                        {selectedModel?.name === model.name ? 'Hide' : 'Inspect'}
                      </Button>
                    </div>
                  </div>
                ))}

                {selectedModel && (
                  <div className="p-4 rounded-lg border bg-slate-50 text-sm space-y-2">
                    <div className="font-semibold text-slate-900">
                      Deployment Spec: {selectedModel.name}
                    </div>
                    <p className="text-slate-700">
                      Namespace: <code>{selectedModel.namespace}</code> • Manifest:{' '}
                      <code>{selectedModel.manifestPath}</code>
                    </p>
                    <pre className="bg-slate-900 text-slate-100 rounded p-3 overflow-x-auto text-xs">
                      {`oc rollout status deployment/${selectedModel.name} -n ${selectedModel.namespace}\nhelm upgrade --install ${selectedModel.name} deployments/helm/ai-models -n ${selectedModel.namespace}`}
                    </pre>
                  </div>
                )}
              </CardContent>
            </Card>
          </TabsContent>

          <TabsContent value="performance" className="space-y-6">
            <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
              <Card>
                <CardHeader>
                  <CardTitle className="text-lg">GPU Temperature (°C)</CardTitle>
                  <CardDescription>Thermal telemetry across GPU worker nodes</CardDescription>
                </CardHeader>
                <CardContent>
                  <ResponsiveContainer width="100%" height={300}>
                    <AreaChart data={performanceSeries}>
                      <CartesianGrid strokeDasharray="3 3" />
                      <XAxis dataKey="time" />
                      <YAxis />
                      <Tooltip />
                      <Area
                        type="monotone"
                        dataKey="gpuTemp"
                        stroke="#f97316"
                        fill="#f97316"
                        fillOpacity={0.35}
                        name="GPU Temp (°C)"
                      />
                    </AreaChart>
                  </ResponsiveContainer>
                </CardContent>
              </Card>

              <Card>
                <CardHeader>
                  <CardTitle className="text-lg">Request Throughput</CardTitle>
                  <CardDescription>Requests per minute across inference pods</CardDescription>
                </CardHeader>
                <CardContent>
                  <ResponsiveContainer width="100%" height={300}>
                    <BarChart data={performanceSeries}>
                      <CartesianGrid strokeDasharray="3 3" />
                      <XAxis dataKey="time" />
                      <YAxis />
                      <Tooltip />
                      <Bar dataKey="throughput" fill="#2563eb" name="Requests / min" />
                    </BarChart>
                  </ResponsiveContainer>
                </CardContent>
              </Card>
            </div>
          </TabsContent>

          <TabsContent value="deployments" className="space-y-6">
            <Card>
              <CardHeader>
                <CardTitle className="flex items-center gap-2 text-lg">
                  <GitBranch className="h-5 w-5" />
                  Deployment History
                </CardTitle>
              </CardHeader>
              <CardContent>
                <ResponsiveContainer width="100%" height={360}>
                  <BarChart data={deploymentHistory}>
                    <CartesianGrid strokeDasharray="3 3" />
                    <XAxis dataKey="date" />
                    <YAxis />
                    <Tooltip />
                    <Bar dataKey="successful" stackId="a" fill="#10b981" name="Successful" />
                    <Bar dataKey="failed" stackId="a" fill="#f59e0b" name="Failed" />
                    <Bar dataKey="rollbacks" stackId="a" fill="#ef4444" name="Rollbacks" />
                  </BarChart>
                </ResponsiveContainer>
              </CardContent>
            </Card>
          </TabsContent>

          <TabsContent value="infrastructure" className="space-y-6">
            <Card>
              <CardHeader>
                <CardTitle className="flex items-center gap-2 text-lg">
                  <Server className="h-5 w-5" />
                  Cluster Nodes
                </CardTitle>
              </CardHeader>
              <CardContent className="space-y-4">
                {nodes.map((node) => (
                  <div
                    key={node.name}
                    className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 p-4 border rounded-lg bg-white"
                  >
                    <div className="flex items-center gap-4">
                      {getStatusIcon(node.status)}
                      <div>
                        <h3 className="font-semibold text-slate-900">{node.name}</h3>
                        <p className="text-sm text-slate-600">{node.type} Node</p>
                      </div>
                    </div>
                    <div className="flex flex-wrap items-center gap-6">
                      <div className="text-right">
                        <p className="text-sm">CPU: {node.cpuPercent}%</p>
                        <Progress value={node.cpuPercent} className="w-20 h-2" />
                      </div>
                      <div className="text-right">
                        <p className="text-sm">Memory: {node.memoryPercent}%</p>
                        <Progress value={node.memoryPercent} className="w-20 h-2" />
                      </div>
                      {node.gpuPercent !== null && (
                        <div className="text-right">
                          <p className="text-sm">GPU: {node.gpuPercent}%</p>
                          <Progress value={node.gpuPercent} className="w-20 h-2" />
                        </div>
                      )}
                      {getStatusBadge(node.status)}
                    </div>
                  </div>
                ))}
              </CardContent>
            </Card>
          </TabsContent>
        </Tabs>
      </div>
    </div>
  );
};

export default MLOpsDashboard;
