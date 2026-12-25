GRANT SELECT, INSERT, UPDATE, DELETE
ON TABLE
  public.profiles,
  public.brands,
  public.brand_kits,
  public.provider_keys,
  public.generations
TO service_role;
