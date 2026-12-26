import { useMutation } from "@tanstack/react-query";
import { useState } from "react";
import { Navigate, useLocation } from "react-router";
import { useAuth } from "../auth/AuthContext";

export function LoginPage() {
  const { user, logIn, register } = useAuth();
  const location = useLocation();
  const [isNew, setIsNew] = useState(false);
  const submit = useMutation({
    mutationFn: (form: FormData) => {
      const field = (name: string) => String(form.get(name) ?? "");
      return isNew
        ? register(field("name"), field("email"), field("password"))
        : logIn(field("email"), field("password"));
    },
  });

  if (user) {
    const from = (location.state as { from?: string } | null)?.from;
    return <Navigate to={from ?? "/"} replace />;
  }
  return (
    <form
      className="narrow"
      onSubmit={(e) => {
        e.preventDefault();
        submit.mutate(new FormData(e.currentTarget));
      }}
    >
      <title>Log in | ClinicalTrials Intelligence</title>
      <h1>{isNew ? "Create an account" : "Log in"}</h1>
      <p>With an account you can save trials to collections and add notes.</p>
      {isNew && (
        <label className="field">
          Name
          <input name="name" required maxLength={120} autoComplete="name" />
        </label>
      )}
      <label className="field">
        Email
        <input name="email" type="email" required autoComplete="email" />
      </label>
      <label className="field">
        Password
        <input
          name="password"
          type="password"
          required
          minLength={isNew ? 10 : undefined}
          maxLength={128}
          autoComplete={isNew ? "new-password" : "current-password"}
        />
        {isNew && <span className="note">At least 10 characters</span>}
      </label>
      {submit.error && <p className="form-error" role="alert">{submit.error.message}</p>}
      <button type="submit" className="primary" disabled={submit.isPending}>
        {isNew ? "Create account" : "Log in"}
      </button>
      <p>
        {isNew ? "Already have an account? " : "New here? "}
        <button
          type="button"
          className="link"
          onClick={() => {
            submit.reset();
            setIsNew(!isNew);
          }}
        >
          {isNew ? "Log in" : "Create an account"}
        </button>
      </p>
    </form>
  );
}
