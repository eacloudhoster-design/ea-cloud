import PortalAnalytics from "@/components/PortalAnalytics";
import { useAuth, usePortalRedirect } from "@/contexts/AuthContext";

export default function AdminDashboard() {
  usePortalRedirect();
  const { user } = useAuth();

  return <PortalAnalytics platform={false} name={[user?.firstName, user?.lastName].filter(Boolean).join(" ")} />;
}
