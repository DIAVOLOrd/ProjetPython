class ErreurMetier(Exception):
    pass


class ErreurValidation(ErreurMetier):
    pass


class ErreurDoublon(ErreurMetier):
    pass


class ErreurIntrouvable(ErreurMetier):
    pass


class ErreurRegleMetier(ErreurMetier):
    pass


class ErreurIncoherenceSejour(ErreurValidation):
    def __init__(self, message, id_service):
        super().__init__(message)
        self.id_service = id_service


class ErreurConflitAffectation(ErreurRegleMetier):
    def __init__(self, message, id_service):
        super().__init__(message)
        self.id_service = id_service