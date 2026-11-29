/* frontend/src/config/permissions.ts — Single frontend source of truth for RBAC, routes & sidebar */

export type RoleName =
  | 'admin'
  | 'clinician'
  | 'care_coordinator'
  | 'front_desk'
  | 'analyst'
  | 'viewer';

export const ROLE_PERMISSIONS: Record<string, Set<string>> = {
  admin: new Set([
    'dashboard:view',
    'predict:individual',
    'explain:view',
    'predict:uncertainty',
    'predict:batch',
    'interventions:plan',
    'appointments:view',
    'appointments:create',
    'appointments:delete',
    'patients:view',
    'patients:view_limited',
    'dataset:view',
    'models:view',
    'models:ablation',
    'fairness:view',
    'monitoring:view',
    'limitations:view',
    'simulator:run',
    'reports:export',
    'admin:retrain',
    'admin:users',
    'users:approve',
    'admin:audit',
  ]),
  clinician: new Set([
    'dashboard:view',
    'predict:individual',
    'explain:view',
    'predict:uncertainty',
    'interventions:plan',
    'appointments:view',
    'patients:view',
    'limitations:view',
    'reports:export',
  ]),
  care_coordinator: new Set([
    'dashboard:view',
    'predict:individual',
    'explain:view',
    'predict:uncertainty',
    'predict:batch',
    'interventions:plan',
    'appointments:view',
    'appointments:create',
    'patients:view',
    'limitations:view',
    'simulator:run',
    'reports:export',
  ]),
  front_desk: new Set([
    'dashboard:view',
    'predict:individual',
    'appointments:view',
    'appointments:create',
    'patients:view_limited',
  ]),
  analyst: new Set([
    'dashboard:view',
    'dataset:view',
    'models:view',
    'models:ablation',
    'fairness:view',
    'monitoring:view',
    'limitations:view',
    'simulator:run',
    'reports:export',
  ]),
  viewer: new Set([
    'dashboard:view',
    'dataset:view',
    'models:view',
    'limitations:view',
  ]),
};

export interface NavItemConfig {
  id: string;
  label: string;
  to: string;
  permission?: string;
}

export interface NavSectionConfig {
  section: string;
  items: NavItemConfig[];
}

export const SIDEBAR_CONFIG: NavSectionConfig[] = [
  {
    section: 'OVERVIEW',
    items: [
      { id: 'dashboard', label: 'Dashboard', to: '/', permission: 'dashboard:view' },
      { id: 'dataset', label: 'Dataset Intelligence', to: '/dataset', permission: 'dataset:view' },
    ],
  },
  {
    section: 'APPOINTMENTS',
    items: [
      { id: 'appointments', label: 'Appointment Mgmt', to: '/appointments', permission: 'appointments:view' },
      { id: 'predict', label: 'Individual Prediction', to: '/predict', permission: 'predict:individual' },
      { id: 'batch', label: 'Batch Prediction', to: '/batch', permission: 'predict:batch' },
    ],
  },
  {
    section: 'AI INTELLIGENCE',
    items: [
      { id: 'explainability', label: 'AI Explainability', to: '/explainability', permission: 'explain:view' },
      { id: 'what-if', label: 'What-If Analysis', to: '/what-if', permission: 'explain:view' },
      { id: 'uncertainty', label: 'Pred. Uncertainty', to: '/uncertainty', permission: 'predict:uncertainty' },
    ],
  },
  {
    section: 'MODEL LAB',
    items: [
      { id: 'leaderboard', label: 'Model Leaderboard', to: '/leaderboard', permission: 'models:view' },
      { id: 'performance', label: 'Performance Analytics', to: '/performance', permission: 'models:view' },
      { id: 'ablation', label: 'Optimization & Ablation', to: '/ablation', permission: 'models:ablation' },
      { id: 'monitoring', label: 'Model Monitoring', to: '/monitoring', permission: 'monitoring:view' },
    ],
  },
  {
    section: 'HOSPITAL OPERATIONS',
    items: [
      { id: 'interventions', label: 'Intervention Planner', to: '/interventions', permission: 'interventions:plan' },
      { id: 'simulator', label: 'Impact Simulator', to: '/simulator', permission: 'simulator:run' },
    ],
  },
  {
    section: 'RESPONSIBLE AI',
    items: [
      { id: 'fairness', label: 'Fairness Analysis', to: '/fairness', permission: 'fairness:view' },
      { id: 'limitations', label: 'Model Limitations', to: '/limitations', permission: 'limitations:view' },
    ],
  },
  {
    section: 'PROJECT',
    items: [
      { id: 'help', label: 'Help', to: '/docs' },
    ],
  },
  {
    section: 'ADMIN',
    items: [
      { id: 'users', label: 'User Management', to: '/users', permission: 'admin:users' },
      { id: 'audit', label: 'Audit Log', to: '/audit', permission: 'admin:audit' },
    ],
  },
];

export const ROUTE_PERMISSION_BY_PATH: Record<string, string | undefined> = Object.fromEntries(
  SIDEBAR_CONFIG.flatMap((sec) => sec.items.map((item) => [item.to, item.permission])),
);
