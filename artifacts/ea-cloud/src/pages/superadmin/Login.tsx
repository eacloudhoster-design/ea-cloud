import { useState, useLayoutEffect } from "react";
import { useLocation } from "wouter";
import { motion } from "framer-motion";
import { loginErrorMessage } from "@/lib/login-error";
import { OrbitalLogo } from "@/components/OrbitalLogo";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { usePortalLogin } from "@/hooks/use-portal-login";
import { useAuth } from "@/contexts/AuthContext";
import { Loader2, ShieldCheck } from "lucide-react";

export default function SuperAdminLogin() {
  const [, setLocation] = useLocation();
  const { login, user, isLoading: restoringSession, sessionError } = useAuth();
  useLayoutEffect(() => { if(!restoringSession && !sessionError && user?.status === "approved") setLocation(user.role === "superadmin" ? "/superadmin/dashboard" : "/admin/dashboard", {replace:true}); },[user,restoringSession,sessionError,setLocation]);
  const loginMutation = usePortalLogin();
  const [form, setForm] = useState({ email: "", password: "" });
  const [error, setError] = useState("");

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    try {
      const result = await loginMutation.mutateAsync({ data: { ...form, role: "superadmin" } });
      if (result.user.role !== "superadmin") {
        setError("Access denied. Super admin credentials required.");
        return;
      }
      login(result.user, result.token);
      setLocation("/superadmin/dashboard", {replace:true});
    } catch (err: unknown) {
      setError(loginErrorMessage(err));
    }
  };


  return (
    <div className="min-h-screen flex items-center justify-center px-4" style={{ background: "radial-gradient(ellipse at top, #16181D 0%, #080808 50%, #000 100%)" }}>
      <div className="fixed inset-0 pointer-events-none" style={{ backgroundImage: "radial-gradient(ellipse at 50% 0%, rgba(50,132,255,0.15) 0%, transparent 60%)" }} />
      <motion.div initial={{ opacity: 0, y: 30 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.6 }} className="w-full max-w-sm">
        <motion.div animate={{ y: [0, -12, 0] }} transition={{ duration: 5, repeat: Infinity, ease: "easeInOut" }} className="flex justify-center mb-8">
          <div className="relative">
            <div className="absolute inset-0 rounded-full bg-slate-500/30 blur-3xl scale-200" />
            <OrbitalLogo className="relative w-24 h-24" />
          </div>
        </motion.div>

        <div className="relative rounded-2xl overflow-hidden" style={{ border: "1px solid rgba(50,132,255,0.3)", boxShadow: "0 0 50px rgba(50,132,255,0.1), 0 0 100px rgba(0,0,0,0.5)", background: "rgba(22,24,29,0.95)", backdropFilter: "blur(20px)" }}>
          <div className="absolute top-0 left-0 right-0 h-px bg-gradient-to-r from-transparent via-slate-500/60 to-transparent" />
          <div className="p-8">
            <div className="text-center mb-6">
              <div className="inline-flex items-center gap-2 px-3 py-1.5 rounded-full border border-slate-500/30 bg-slate-500/10 text-slate-400 text-xs font-medium mb-4">
                <ShieldCheck className="w-3.5 h-3.5" />
                RESTRICTED ACCESS
              </div>
              <h1 className="text-2xl font-bold text-white tracking-wide">Super Admin Portal</h1>
              <p className="text-white/40 text-xs mt-2">Master Control Interface</p>
            </div>
            <form onSubmit={handleSubmit} className="space-y-4">
              <div>
                <Label className="text-white/60 text-xs mb-2 block uppercase tracking-wider">Email</Label>
                <Input type="email" value={form.email} onChange={e => setForm(f => ({ ...f, email: e.target.value }))} placeholder="superadmin@eacloud.com" required className="bg-slate-950/30 border-slate-500/20 text-white placeholder:text-white/20 focus:border-slate-400/60 h-11" />
              </div>
              <div>
                <Label className="text-white/60 text-xs mb-2 block uppercase tracking-wider">Password</Label>
                <Input type="password" value={form.password} onChange={e => setForm(f => ({ ...f, password: e.target.value }))} placeholder="••••••••" required className="bg-slate-950/30 border-slate-500/20 text-white placeholder:text-white/20 focus:border-slate-400/60 h-11" />
              </div>
              {error && <p className="text-red-400 text-xs text-center">{error}</p>}
              <Button type="submit" disabled={loginMutation.isPending} className="w-full h-11 bg-gradient-to-r from-slate-600 to-slate-800 hover:from-slate-500 hover:to-slate-700 text-white font-bold tracking-wider shadow-[0_0_25px_rgba(50,132,255,0.35)] transition-all duration-300 mt-1">
                {loginMutation.isPending ? <Loader2 className="w-4 h-4 animate-spin" /> : "ACCESS PORTAL"}
              </Button>
            </form>
          </div>
        </div>
        <p className="text-center text-white/15 text-xs mt-6 uppercase tracking-widest">EA Host — Owner Control Layer</p>
      </motion.div>
    </div>
  );
}
