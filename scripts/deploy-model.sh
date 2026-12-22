#!/usr/bin/env bash

# OpenShift AI Model Deployment Script
# Handles prerequisite checks, RBAC setup, Helm deployment, and rollout checks.

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(dirname "$SCRIPT_DIR")"
LOG_FILE="/tmp/model-deployment-$(date +%Y%m%d-%H%M%S).log"

MODEL_TYPE="llama-7b"
NAMESPACE="ai-models"
ENVIRONMENT="staging"
DRY_RUN="false"
VERBOSE="false"
TIMEOUT="600"

RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m'

log_info() {
  printf '%b[INFO]%b %s\n' "$BLUE" "$NC" "$1" | tee -a "$LOG_FILE"
}

log_success() {
  printf '%b[SUCCESS]%b %s\n' "$GREEN" "$NC" "$1" | tee -a "$LOG_FILE"
}

log_warning() {
  printf '%b[WARNING]%b %s\n' "$YELLOW" "$NC" "$1" | tee -a "$LOG_FILE"
}

log_error() {
  printf '%b[ERROR]%b %s\n' "$RED" "$NC" "$1" | tee -a "$LOG_FILE" >&2
}

usage() {
  cat << EOF
Usage: $0 [OPTIONS]

Deploy AI models to an OpenShift cluster with validation and monitoring.

OPTIONS:
    -m, --model-type TYPE      Model type (llama-7b, llama-13b, llama-70b, stable-diffusion, code-llama)
    -n, --namespace NAME       Target namespace (default: ai-models)
    -e, --environment ENV      Target environment (dev, staging, production)
    -d, --dry-run              Perform dry run without mutating the cluster
    -v, --verbose              Enable verbose Helm debug output
    -t, --timeout SECONDS      Rollout timeout in seconds (default: 600)
    -h, --help                 Show this help message
EOF
  exit 0
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    -m|--model-type)
      MODEL_TYPE="$2"
      shift 2
      ;;
    -n|--namespace)
      NAMESPACE="$2"
      shift 2
      ;;
    -e|--environment)
      ENVIRONMENT="$2"
      shift 2
      ;;
    -d|--dry-run)
      DRY_RUN="true"
      shift
      ;;
    -v|--verbose)
      VERBOSE="true"
      shift
      ;;
    -t|--timeout)
      TIMEOUT="$2"
      shift 2
      ;;
    -h|--help)
      usage
      ;;
    *)
      log_error "Unknown option: $1"
      exit 1
      ;;
  esac
done

is_valid_model() {
  case "$1" in
    llama-7b|llama-13b|llama-70b|stable-diffusion|code-llama) return 0 ;;
    *) return 1 ;;
  esac
}

check_prerequisites() {
  log_info "Checking prerequisites..."

  local required_tools=("oc" "kubectl" "helm" "jq")
  for tool in "${required_tools[@]}"; do
    if ! command -v "$tool" >/dev/null 2>&1; then
      log_error "$tool is not installed or not in PATH"
      exit 1
    fi
  done

  if ! oc whoami >/dev/null 2>&1; then
    log_error "Not logged in to OpenShift cluster. Run: oc login <server-url>"
    exit 1
  fi

  if ! is_valid_model "$MODEL_TYPE"; then
    log_error "Invalid model type: $MODEL_TYPE"
    exit 1
  fi

  log_success "Prerequisites check passed"
}

check_resources() {
  log_info "Checking cluster GPU nodes and storage classes..."

  local gpu_nodes
  gpu_nodes=$(oc get nodes -l accelerator=h100 --no-headers | wc -l)
  if [[ "$gpu_nodes" -eq 0 ]]; then
    log_error "No GPU nodes found with label accelerator=h100"
    exit 1
  fi
  log_info "Found $gpu_nodes GPU node(s)"

  local storage_classes
  storage_classes=$(oc get storageclass --no-headers | wc -l)
  if [[ "$storage_classes" -eq 0 ]]; then
    log_error "No storage classes available"
    exit 1
  fi

  log_success "Resource check completed"
}

setup_namespace() {
  log_info "Setting up namespace: $NAMESPACE"

  if oc get namespace "$NAMESPACE" >/dev/null 2>&1; then
    log_info "Namespace $NAMESPACE already exists"
  elif [[ "$DRY_RUN" == "true" ]]; then
    log_info "[DRY RUN] Would create namespace: $NAMESPACE"
  else
    oc create namespace "$NAMESPACE"
    log_success "Created namespace: $NAMESPACE"
  fi

  if [[ "$DRY_RUN" == "true" ]]; then
    log_info "[DRY RUN] Would apply RBAC and NetworkPolicy manifests"
  else
    oc apply -f "$PROJECT_DIR/deployments/openshift/rbac/" -n "$NAMESPACE"
    oc apply -f "$PROJECT_DIR/deployments/openshift/network-policies/" -n "$NAMESPACE"
    log_success "RBAC and NetworkPolicies configured"
  fi
}

deploy_model() {
  log_info "Deploying model: $MODEL_TYPE"

  local helm_release="${MODEL_TYPE}-${ENVIRONMENT}"
  local values_file="$PROJECT_DIR/deployments/helm/ai-models/values-${ENVIRONMENT}.yaml"
  if [[ ! -f "$values_file" ]]; then
    log_warning "Environment values file not found ($values_file); falling back to values.yaml"
    values_file="$PROJECT_DIR/deployments/helm/ai-models/values.yaml"
  fi

  local helm_args=(
    "upgrade" "--install" "$helm_release"
    "$PROJECT_DIR/deployments/helm/ai-models/"
    "--namespace" "$NAMESPACE"
    "--values" "$values_file"
    "--timeout" "${TIMEOUT}s"
    "--wait"
  )

  case "$MODEL_TYPE" in
    llama-7b)
      helm_args+=("--set" "llama.enabled=true" "--set" "llama.model.size=7b" "--set" "stableDiffusion.enabled=false")
      ;;
    llama-13b)
      helm_args+=("--set" "llama.enabled=true" "--set" "llama.model.size=13b" "--set" "stableDiffusion.enabled=false")
      ;;
    llama-70b)
      helm_args+=(
        "--set" "llama.enabled=true"
        "--set" "llama.model.size=70b"
        "--set" "stableDiffusion.enabled=false"
        "--set" "llama.resources.requests.memory=128Gi"
        "--set" 'llama.resources.requests.nvidia\.com/gpu=4'
      )
      ;;
    stable-diffusion)
      helm_args+=("--set" "llama.enabled=false" "--set" "stableDiffusion.enabled=true")
      ;;
    code-llama)
      helm_args+=(
        "--set" "llama.enabled=true"
        "--set" "llama.model.size=7b"
        "--set" "llama.model.variant=code"
        "--set" "stableDiffusion.enabled=false"
      )
      ;;
  esac

  if [[ "$DRY_RUN" == "true" ]]; then
    helm_args+=("--dry-run")
    log_info "[DRY RUN] Running helm ${helm_args[*]}"
  fi

  if [[ "$VERBOSE" == "true" ]]; then
    helm_args+=("--debug")
  fi

  helm "${helm_args[@]}"
  log_success "Model deployment completed"
}

monitor_deployment() {
  if [[ "$DRY_RUN" == "true" ]]; then
    log_info "[DRY RUN] Skipping rollout verification"
    return 0
  fi

  local helm_release="${MODEL_TYPE}-${ENVIRONMENT}"
  local deployment_name
  case "$MODEL_TYPE" in
    llama-7b|code-llama) deployment_name="${helm_release}-ai-models-llama-7b" ;;
    llama-13b) deployment_name="${helm_release}-ai-models-llama-13b" ;;
    llama-70b) deployment_name="${helm_release}-ai-models-llama-70b" ;;
    stable-diffusion) deployment_name="${helm_release}-ai-models-sd-xl" ;;
  esac

  log_info "Waiting for deployment/$deployment_name in $NAMESPACE..."
  if oc rollout status "deployment/$deployment_name" -n "$NAMESPACE" --timeout="${TIMEOUT}s"; then
    log_success "Deployment $deployment_name is ready"
  else
    log_error "Deployment $deployment_name failed rollout"
    oc logs -l "app.kubernetes.io/instance=$helm_release" -n "$NAMESPACE" --tail=50 || true
    exit 1
  fi
}

cleanup() {
  if [[ -f "$LOG_FILE" ]]; then
    log_info "Deployment log saved to: $LOG_FILE"
  fi
}

main() {
  trap cleanup EXIT
  log_info "Starting OpenShift AI model deployment ($MODEL_TYPE / $ENVIRONMENT / $NAMESPACE)"
  check_prerequisites
  check_resources
  setup_namespace
  deploy_model
  monitor_deployment
  log_success "Deployment completed successfully"
}

main "$@"
