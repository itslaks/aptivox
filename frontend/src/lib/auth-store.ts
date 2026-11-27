import { create } from "zustand";

export interface UserProfile {
  id: string;
  email: string;
  role: "admin" | "reviewer" | "candidate";
  first_name: string;
  last_name: string;
  phone?: string | null;
  skills: string[];
  onboarded: boolean;
  verified: boolean;
  active: boolean;
  blurhash?: string | null;
}

interface AuthState {
  user: UserProfile | null;
  token: string | null;
  isAuthenticated: boolean;
  login: (user: UserProfile, token: string) => void;
  logout: () => void;
  updateUser: (partial: Partial<UserProfile>) => void;
  initialize: () => void;
}

export const useAuthStore = create<AuthState>((set) => ({
  user: null,
  token: null,
  isAuthenticated: false,
  login: (user, token) => {
    if (typeof window !== "undefined") {
      localStorage.setItem("aptivox_token", token);
      localStorage.setItem("aptivox_user", JSON.stringify(user));
    }
    set({ user, token, isAuthenticated: true });
  },
  logout: () => {
    if (typeof window !== "undefined") {
      localStorage.removeItem("aptivox_token");
      localStorage.removeItem("aptivox_user");
      localStorage.removeItem("skilltest_token");
      localStorage.removeItem("skilltest_user");
    }
    set({ user: null, token: null, isAuthenticated: false });
  },
  updateUser: (partial) => {
    set((state) => {
      if (!state.user) return state;
      const updated = { ...state.user, ...partial };
      if (typeof window !== "undefined") {
        localStorage.setItem("aptivox_user", JSON.stringify(updated));
      }
      return { user: updated };
    });
  },
  initialize: () => {
    if (typeof window === "undefined") return;
    try {
      const storedToken =
        localStorage.getItem("aptivox_token") || localStorage.getItem("skilltest_token");
      const storedUser =
        localStorage.getItem("aptivox_user") || localStorage.getItem("skilltest_user");
      if (storedToken && storedUser) {
        set({
          token: storedToken,
          user: JSON.parse(storedUser),
          isAuthenticated: true,
        });
      }
    } catch (e) {
      console.error("Failed to parse stored auth", e);
    }
  },
}));
