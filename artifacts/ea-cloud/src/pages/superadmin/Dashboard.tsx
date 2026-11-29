import PortalAnalytics from "@/components/PortalAnalytics";
import { usePortalRedirect } from "@/contexts/AuthContext";

export default function SuperAdminDashboard() {
  usePortalRedirect();
  return <PortalAnalytics platform />;
}
