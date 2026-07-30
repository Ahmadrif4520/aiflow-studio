/** Application types for AIFlow Studio */

/** Service status types */
export type ServiceStatus = 'connected' | 'disconnected' | 'checking';

/** Service health information */
export interface ServiceHealth {
  service: string;
  status: ServiceStatus;
  details?: string;
}

/** API health response */
export interface HealthResponse {
  status: string;
  version: string;
  services: {
    firebase: ServiceHealth;
    cloudinary: ServiceHealth;
  };
}

/** User information */
export interface User {
  uid: string;
  email: string | null;
  displayName: string | null;
  photoURL: string | null;
}

/** Navigation item */
export interface NavItem {
  title: string;
  href: string;
  icon: React.ComponentType<{ className?: string }>;
}

/** Dashboard card props */
export interface DashboardCardProps {
  title: string;
  description: string;
  status: ServiceStatus;
  icon: React.ComponentType<{ className?: string }>;
}

/** Settings tab */
export type SettingsTab = 'general' | 'system' | 'developer' | 'connections' | 'marketplace';
