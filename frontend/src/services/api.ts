/** API service for backend communication. */

import type { HealthResponse } from '@/types';

const API_BASE_URL = '/api';

/**
 * Fetch health status from backend.
 */
export async function fetchHealth(): Promise<HealthResponse> {
  const response = await fetch(`${API_BASE_URL}/health`);
  
  if (!response.ok) {
    throw new Error(`Health check failed: ${response.statusText}`);
  }
  
  return response.json();
}
