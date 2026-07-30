/** Dashboard page with system status cards. */

import { useEffect, useState } from 'react';
import { motion } from 'framer-motion';
import { 
  Server, 
  Database, 
  Cloud, 
  Shield,
  Activity
} from 'lucide-react';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Badge } from '@/components/ui/badge';
import { fetchHealth } from '@/services/api';
import type { ServiceStatus, DashboardCardProps } from '@/types';

/** Status badge component */
function StatusBadge({ status }: { status: ServiceStatus }) {
  const variants: Record<ServiceStatus, 'success' | 'destructive' | 'warning'> = {
    connected: 'success',
    disconnected: 'destructive',
    checking: 'warning',
  };

  const labels: Record<ServiceStatus, string> = {
    connected: 'Connected',
    disconnected: 'Disconnected',
    checking: 'Checking...',
  };

  return (
    <Badge variant={variants[status]}>
      {status === 'checking' && (
        <motion.div
          animate={{ rotate: 360 }}
          transition={{ duration: 1, repeat: Infinity, ease: "linear" }}
          className="w-3 h-3 border-2 border-current border-t-transparent rounded-full mr-1"
        />
      )}
      {labels[status]}
    </Badge>
  );
}

/** Dashboard card component */
function DashboardCard({ title, description, status, icon: Icon }: DashboardCardProps) {
  return (
    <motion.div
      initial={{ opacity: 0, y: 20 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.3 }}
    >
      <Card className="h-full">
        <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
          <CardTitle className="text-sm font-medium">
            {title}
          </CardTitle>
          <Icon className="h-4 w-4 text-muted-foreground" />
        </CardHeader>
        <CardContent>
          <div className="flex items-center justify-between">
            <CardDescription>{description}</CardDescription>
            <StatusBadge status={status} />
          </div>
        </CardContent>
      </Card>
    </motion.div>
  );
}

export function Dashboard() {
  const [backendStatus, setBackendStatus] = useState<ServiceStatus>('checking');
  const [firestoreStatus, setFirestoreStatus] = useState<ServiceStatus>('checking');
  const [cloudinaryStatus, setCloudinaryStatus] = useState<ServiceStatus>('checking');
  const [authStatus, setAuthStatus] = useState<ServiceStatus>('checking');

  useEffect(() => {
    async function checkHealth() {
      try {
        const health = await fetchHealth();
        setBackendStatus('connected');
        
        // Check Firebase status
        setFirestoreStatus(
          health.services.firebase.status === 'connected' ? 'connected' : 'disconnected'
        );
        
        // Check Cloudinary status
        setCloudinaryStatus(
          health.services.cloudinary.status === 'connected' ? 'connected' : 'disconnected'
        );

        // Auth is connected if backend is running
        setAuthStatus('connected');
      } catch (error) {
        console.error('Health check failed:', error);
        setBackendStatus('disconnected');
        setFirestoreStatus('disconnected');
        setCloudinaryStatus('disconnected');
        setAuthStatus('disconnected');
      }
    }

    checkHealth();
    
    // Refresh every 30 seconds
    const interval = setInterval(checkHealth, 30000);
    return () => clearInterval(interval);
  }, []);

  const cards: DashboardCardProps[] = [
    {
      title: 'Backend',
      description: 'FastAPI Server',
      status: backendStatus,
      icon: Server,
    },
    {
      title: 'Firestore',
      description: 'Database Connection',
      status: firestoreStatus,
      icon: Database,
    },
    {
      title: 'Cloudinary',
      description: 'Storage Service',
      status: cloudinaryStatus,
      icon: Cloud,
    },
    {
      title: 'Authentication',
      description: 'Firebase Auth',
      status: authStatus,
      icon: Shield,
    },
  ];

  return (
    <div className="space-y-6">
      {/* Header */}
      <div>
        <h1 className="text-3xl font-bold tracking-tight">Dashboard</h1>
        <p className="text-muted-foreground">
          System status and overview
        </p>
      </div>

      {/* Status Cards */}
      <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-4">
        {cards.map((card, index) => (
          <motion.div
            key={card.title}
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.3, delay: index * 0.1 }}
          >
            <DashboardCard {...card} />
          </motion.div>
        ))}
      </div>

      {/* Activity Section */}
      <Card>
        <CardHeader>
          <div className="flex items-center gap-2">
            <Activity className="h-5 w-5" />
            <CardTitle>Recent Activity</CardTitle>
          </div>
          <CardDescription>
            Your recent actions and system events
          </CardDescription>
        </CardHeader>
        <CardContent>
          <div className="text-center py-8 text-muted-foreground">
            <p>No recent activity</p>
            <p className="text-sm mt-1">Activity will appear here as you use the application</p>
          </div>
        </CardContent>
      </Card>
    </div>
  );
}
