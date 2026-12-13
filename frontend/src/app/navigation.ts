import {
  LayoutDashboard,
  Layers,
  Lightbulb,
  FlaskConical,
  Workflow,
  FileChartColumn,
  Plug,
  Settings,
} from "lucide-angular";
export const areas = [
  {
    title: "Overview",
    icon: LayoutDashboard,
    links: [
      ["portfolio", "Portfolio Dashboard"],
      ["dashboard", "Account Dashboard"],
    ],
  },
  {
    title: "Campaigns",
    icon: Layers,
    links: [
      ["campaigns", "Campaign Explorer"],
      ["details", "Campaign Details"],
    ],
  },
  {
    title: "Intelligence",
    icon: Lightbulb,
    links: [
      ["anomalies", "Anomaly Center"],
      ["diagnosis", "Root Cause Analysis"],
      ["recommendations", "Recommendations"],
      ["optimizer", "Budget Optimizer"],
    ],
  },
  {
    title: "Simulation",
    icon: FlaskConical,
    links: [
      ["playground", "What-if Playground"],
      ["backtest", "Historical Backtesting"],
    ],
  },
  {
    title: "Automation",
    icon: Workflow,
    links: [
      ["rules", "Rule Builder"],
      ["approvals", "Approval Queue"],
      ["executions", "Execution History"],
    ],
  },
  {
    title: "Reports",
    icon: FileChartColumn,
    links: [
      ["reports", "Report Generator"],
      ["scheduled", "Scheduled Reports"],
    ],
  },
  {
    title: "Integrations",
    icon: Plug,
    links: [
      ["google-ads", "Google Ads"],
      ["sheets", "Google Sheets"],
      ["monitor", "Sync Monitoring"],
    ],
  },
  {
    title: "Administration",
    icon: Settings,
    links: [
      ["users", "User Management"],
      ["notifications", "Notifications"],
      ["audit", "Audit Logs"],
      ["settings", "Settings"],
    ],
  },
];
