def tema(request):
    """Tema pilihan pengguna, supaya halaman dilukis dengan tema betul dari awal."""
    user = getattr(request, "user", None)
    if not user or not user.is_authenticated:
        return {"tema_pengguna": ""}
    try:
        return {"tema_pengguna": user.preference.theme}
    except AttributeError:
        return {"tema_pengguna": ""}
