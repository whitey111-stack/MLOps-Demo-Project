import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it } from 'vitest';
import MLOpsDashboard from './MLOpsDashboard';

describe('MLOpsDashboard', () => {
  it('renders header, summary cards, and defaults to Overview tab in sample mode', async () => {
    render(<MLOpsDashboard initialPrometheusUrl="" />);

    expect(await screen.findByText('OpenShift MLOps Dashboard')).toBeInTheDocument();
    await waitFor(() => {
      expect(screen.getByRole('button', { name: /Refresh/i })).not.toBeDisabled();
    });
    expect(screen.getByText('Sample Telemetry')).toBeInTheDocument();
    expect(screen.getByText('Cluster Alerts')).toBeInTheDocument();
    expect(screen.queryByText(/Deployed Models/)).not.toBeInTheDocument();
  });

  it('switches tabs properly and filters/inspects deployed models', async () => {
    const user = userEvent.setup();
    render(<MLOpsDashboard initialPrometheusUrl="" />);

    await waitFor(() => {
      expect(screen.getByRole('button', { name: /Refresh/i })).not.toBeDisabled();
    });

    await user.click(screen.getByRole('tab', { name: 'Models' }));
    expect(screen.getByText(/Deployed Models/)).toBeInTheDocument();

    const searchInput = screen.getByLabelText('Filter models');
    await user.type(searchInput, 'Stable Diffusion');
    expect(screen.getByText('Stable Diffusion XL')).toBeInTheDocument();
    expect(screen.queryByText('LLaMA-7B')).not.toBeInTheDocument();

    await user.click(screen.getByRole('button', { name: 'Inspect' }));
    expect(screen.getByText(/Deployment Spec: stable-diffusion-xl/)).toBeInTheDocument();
  });
});
