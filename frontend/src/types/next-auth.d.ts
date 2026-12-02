import { DefaultUser } from "next-auth";
import type { components } from "@/lib/api/generated";

declare module "next-auth" {
  interface Session {
    accessToken?: string;
    refreshToken?: string;
    username?: string;
    email?: string;
    phone?: string;
    requiresPhone?: boolean;
    sessionExpired?: boolean;
    /** Store shoppers: mobile, country, city and address are all on the profile. */
    profileComplete?: boolean;
  }
  interface Account {
    /** Backend tokens from the social exchange in the `signIn` callback, read by `jwt`. */
    backend?: components["schemas"]["SocialAuthResponse"];
    profileComplete?: boolean;
  }
  interface User extends DefaultUser {
    accessToken?: string;
    refreshToken?: string;
    phone?: string;
    profileComplete?: boolean;
  }
}

declare module "next-auth/jwt" {
  interface JWT {
    accessToken?: string;
    refreshToken?: string;
    username?: string;
    email?: string;
    phone?: string;
    requiresPhone?: boolean;
    sessionExpired?: boolean;
    profileComplete?: boolean;
  }
}
