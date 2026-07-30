/** About page. */

import { motion } from 'framer-motion';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Badge } from '@/components/ui/badge';

export function About() {
  return (
    <div className="space-y-6">
      {/* Header */}
      <div>
        <h1 className="text-3xl font-bold tracking-tight">About</h1>
        <p className="text-muted-foreground">
          About AIFlow Studio
        </p>
      </div>

      {/* About Card */}
      <motion.div
        initial={{ opacity: 0, y: 20 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.5 }}
      >
        <Card className="max-w-2xl mx-auto">
          <CardHeader className="text-center">
            {/* Logo */}
            <div className="mx-auto w-24 h-24 rounded-3xl bg-primary flex items-center justify-center mb-6">
              <span className="text-primary-foreground font-bold text-4xl">AI</span>
            </div>
            
            <CardTitle className="text-3xl">AIFlow Studio</CardTitle>
            <div className="flex items-center justify-center gap-2 mt-2">
              <Badge variant="outline" className="text-sm">
                Version 1.0.0
              </Badge>
            </div>
            <CardDescription className="text-lg mt-4">
              Build Once. Configure Forever.
            </CardDescription>
          </CardHeader>
          
          <CardContent className="space-y-6">
            {/* Description */}
            <div className="text-center space-y-4">
              <p className="text-muted-foreground">
                AIFlow Studio is a Creative AI Operating System designed to help you 
                build and configure AI-powered workflows without writing code.
              </p>
              
              <p className="text-muted-foreground">
                Our mission is to make AI accessible to everyone by providing a 
                visual, intuitive interface for creating complex AI applications.
              </p>
            </div>

            {/* Features */}
            <div className="border-t pt-6">
              <h3 className="font-semibold text-center mb-4">Key Features</h3>
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                <div className="flex items-start gap-3 p-3 rounded-lg border">
                  <div className="w-8 h-8 rounded-full bg-primary/10 flex items-center justify-center shrink-0">
                    <span className="text-primary text-sm">✓</span>
                  </div>
                  <div>
                    <p className="font-medium text-sm">Visual Workflow Builder</p>
                    <p className="text-xs text-muted-foreground">
                      Create AI workflows with drag-and-drop
                    </p>
                  </div>
                </div>
                
                <div className="flex items-start gap-3 p-3 rounded-lg border">
                  <div className="w-8 h-8 rounded-full bg-primary/10 flex items-center justify-center shrink-0">
                    <span className="text-primary text-sm">✓</span>
                  </div>
                  <div>
                    <p className="font-medium text-sm">No-Code Configuration</p>
                    <p className="text-xs text-muted-foreground">
                      Configure everything from the UI
                    </p>
                  </div>
                </div>
                
                <div className="flex items-start gap-3 p-3 rounded-lg border">
                  <div className="w-8 h-8 rounded-full bg-primary/10 flex items-center justify-center shrink-0">
                    <span className="text-primary text-sm">✓</span>
                  </div>
                  <div>
                    <p className="font-medium text-sm">AI-Powered Automation</p>
                    <p className="text-xs text-muted-foreground">
                      Leverage AI for creative tasks
                    </p>
                  </div>
                </div>
                
                <div className="flex items-start gap-3 p-3 rounded-lg border">
                  <div className="w-8 h-8 rounded-full bg-primary/10 flex items-center justify-center shrink-0">
                    <span className="text-primary text-sm">✓</span>
                  </div>
                  <div>
                    <p className="font-medium text-sm">Extensible Platform</p>
                    <p className="text-xs text-muted-foreground">
                      Add custom integrations easily
                    </p>
                  </div>
                </div>
              </div>
            </div>

            {/* Version Info */}
            <div className="border-t pt-6">
              <div className="flex items-center justify-between text-sm text-muted-foreground">
                <span>Version 1.0.0</span>
                <span>© 2024 AIFlow Studio</span>
              </div>
            </div>
          </CardContent>
        </Card>
      </motion.div>
    </div>
  );
}
