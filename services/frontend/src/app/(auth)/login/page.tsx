"use client";

import { useState, useEffect } from "react";
import { useRouter } from "next/navigation";
import { motion } from "framer-motion";
import { Zap, Mail, Lock, Eye, EyeOff, AlertCircle } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
// import { ThemeToggle } from "@/components/dashboard/theme/theme-toggle"; // Comentado: tema oscuro por defecto
import { login } from "@/lib/auth";

export default function LoginPage() {
  const router = useRouter();
  // 🔥 Cargar email guardado si existe (recordarme)
  const [email, setEmail] = useState(() => {
    if (typeof window !== 'undefined') {
      return localStorage.getItem('remembered_email') || '';
    }
    return '';
  });
  // 🔥 Cargar contraseña guardada si existe (recordarme)
  const [password, setPassword] = useState(() => {
    if (typeof window !== 'undefined') {
      return localStorage.getItem('remembered_password') || '';
    }
    return '';
  });
  const [showPassword, setShowPassword] = useState(false);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState("");
  const [rememberMe, setRememberMe] = useState(false);
  const [isMounted, setIsMounted] = useState(false);

  // 🔥 Cargar estado de "Recordarme" después de que el componente se monte (evita problemas de SSR)
  useEffect(() => {
    setIsMounted(true);
    if (typeof window !== 'undefined') {
      const savedRememberMe = localStorage.getItem('remember_me') === 'true';
      const savedEmail = localStorage.getItem('remembered_email') || '';
      const savedPassword = localStorage.getItem('remembered_password') || '';
      
      if (savedRememberMe) {
        setRememberMe(true);
        if (savedEmail && !email) {
          setEmail(savedEmail);
        }
        if (savedPassword && !password) {
          setPassword(savedPassword);
        }
      }
    }
  }, []);

  // 🔥 Sincronizar cambios del checkbox con localStorage
  useEffect(() => {
    if (!isMounted) return;
    
    if (rememberMe) {
      // Si se marca, guardar el email y contraseña actuales si existen
      if (email) {
        localStorage.setItem('remembered_email', email);
      }
      if (password) {
        localStorage.setItem('remembered_password', password);
      }
      localStorage.setItem('remember_me', 'true');
    } else {
      // Si se desmarca, limpiar datos guardados
      localStorage.removeItem('remembered_email');
      localStorage.removeItem('remembered_password');
      localStorage.removeItem('remember_me');
    }
  }, [rememberMe, email, password, isMounted]);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setIsLoading(true);
    setError("");
    
    try {
      // 🔥 El email y contraseña ya se guardan automáticamente en el useEffect cuando rememberMe cambia
      // Solo necesitamos asegurarnos de que estén guardados antes del login
      if (rememberMe) {
        if (email) {
          localStorage.setItem('remembered_email', email);
        }
        if (password) {
          localStorage.setItem('remembered_password', password);
        }
        localStorage.setItem('remember_me', 'true');
      }
      
      // Llamar al endpoint de autenticación
      // La función login() ya guarda access_token, refresh_token, 
      // expires_at, y user. También inicia el auto-refresh timer.
      await login(email, password);
      
      // Redirigir a proyectos
      router.push("/dashboard/proyectos");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Error al iniciar sesión");
      // Limpiar inputs cuando hay error
      setPassword("");
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <div className="min-h-screen flex items-center justify-center bg-background relative overflow-hidden">
      {/* Background Pattern */}
      <div className="absolute inset-0 -z-10 opacity-10">
        <div className="absolute inset-0" style={{
          backgroundImage: `radial-gradient(circle at 25px 25px, currentColor 2%, transparent 0%), 
                           radial-gradient(circle at 75px 75px, currentColor 2%, transparent 0%)`,
          backgroundSize: "100px 100px",
          color: "oklch(0.88 0.22 95)"
        }} />
      </div>

      {/* Theme Toggle - Comentado: tema oscuro por defecto */}
      {/* <div className="absolute top-4 right-4">
        <ThemeToggle />
      </div> */}

      {/* Login Card */}
      <motion.div
        initial={{ opacity: 0, y: 20 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.5 }}
        className="w-full max-w-md mx-4"
      >
        <div className="bg-card border border-border rounded-2xl shadow-2xl overflow-hidden">
          {/* Header con gradiente amarillo */}
          <div className="gradient-yellow p-8 text-center relative">
            <div className="absolute inset-0 bg-gradient-to-br from-primary/20 to-transparent" />
            <motion.div
              initial={{ scale: 0 }}
              animate={{ scale: 1 }}
              transition={{ delay: 0.2, type: "spring", stiffness: 200 }}
              className="relative"
            >
              <div className="w-20 h-20 mx-auto mb-4 bg-black rounded-2xl flex items-center justify-center glow-yellow-strong">
                <Zap className="w-10 h-10 text-primary" fill="currentColor" />
              </div>
              <h1 className="text-3xl font-bold text-black mb-2">
                AI Factory
              </h1>
            </motion.div>
          </div>

          {/* Form */}
          <div className="p-8">
            <motion.div
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              transition={{ delay: 0.3 }}
            >
              <form onSubmit={handleSubmit} className="space-y-6">
                {/* Error Message */}
                {error && (
                  <motion.div
                    initial={{ opacity: 0, y: -10 }}
                    animate={{ opacity: 1, y: 0 }}
                    className="bg-red-50 dark:bg-red-900/20 border border-red-200 dark:border-red-800 rounded-lg p-3 flex items-center gap-2 text-red-800 dark:text-red-200"
                  >
                    <AlertCircle className="h-4 w-4 flex-shrink-0" />
                    <p className="text-sm">{error}</p>
                  </motion.div>
                )}

                {/* Email */}
                <div className="space-y-2">
                  <Label htmlFor="email" className="text-foreground font-medium">
                    Correo Electrónico
                  </Label>
                  <div className="relative">
                    <Mail className="absolute left-3 top-1/2 -translate-y-1/2 w-5 h-5 text-muted-foreground" />
                    <Input
                      id="email"
                      type="email"
                      placeholder="tu@email.com"
                      value={email}
                      onChange={(e) => setEmail(e.target.value)}
                      className="pl-11 h-12 border-2 focus:border-primary focus:ring-primary"
                      required
                    />
                  </div>
                </div>

                {/* Password */}
                <div className="space-y-2">
                  <Label htmlFor="password" className="text-foreground font-medium">
                    Contraseña
                  </Label>
                  <div className="relative">
                    <Lock className="absolute left-3 top-1/2 -translate-y-1/2 w-5 h-5 text-muted-foreground" />
                    <Input
                      id="password"
                      type={showPassword ? "text" : "password"}
                      placeholder="••••••••"
                      value={password}
                      onChange={(e) => setPassword(e.target.value)}
                      className="pl-11 pr-11 h-12 border-2 focus:border-primary focus:ring-primary"
                      required
                    />
                    <button
                      type="button"
                      onClick={() => setShowPassword(!showPassword)}
                      className="absolute right-3 top-1/2 -translate-y-1/2 text-muted-foreground hover:text-foreground transition-colors"
                    >
                      {showPassword ? (
                        <EyeOff className="w-5 h-5" />
                      ) : (
                        <Eye className="w-5 h-5" />
                      )}
                    </button>
                  </div>
                </div>

                {/* Remember & Forgot */}
                <div className="flex items-center justify-between text-sm">
                  <label className="flex items-center gap-2 cursor-pointer">
                    <input
                      type="checkbox"
                      checked={rememberMe}
                      onChange={(e) => setRememberMe(e.target.checked)}
                      className="w-4 h-4 rounded border-2 border-border text-primary focus:ring-primary focus:ring-offset-0 cursor-pointer"
                    />
                    <span className="text-muted-foreground">Recordarme</span>
                  </label>
                  <a
                    href="#"
                    className="text-primary hover:text-primary/80 font-medium transition-colors"
                    onClick={(e) => {
                      e.preventDefault();
                      // TODO: Implementar recuperación de contraseña
                      alert('Funcionalidad de recuperación de contraseña próximamente');
                    }}
                  >
                    ¿Olvidaste tu contraseña?
                  </a>
                </div>

                {/* Submit Button */}
                <Button
                  type="submit"
                  disabled={isLoading}
                  className="w-full h-12 text-base font-semibold bg-primary hover:bg-primary/90 text-primary-foreground shadow-lg hover:shadow-xl transition-all duration-200 glow-yellow"
                >
                  {isLoading ? (
                    <motion.div
                      animate={{ rotate: 360 }}
                      transition={{ duration: 1, repeat: Infinity, ease: "linear" }}
                      className="w-5 h-5 border-2 border-black/30 border-t-black rounded-full"
                    />
                  ) : (
                    "Iniciar Sesión"
                  )}
                </Button>
              </form>
            </motion.div>
          </div>
        </div>

        {/* Footer */}
        <p className="text-center mt-6 text-sm text-muted-foreground">
          © 2025 AI Factory. Todos los derechos reservados.
        </p>
      </motion.div>
    </div>
  );
}

