CREATE TABLE IF NOT EXISTS services (
    id_service        INT AUTO_INCREMENT PRIMARY KEY,
    nom               VARCHAR(100) NOT NULL UNIQUE,
    categorie         VARCHAR(100) NOT NULL,
    description       TEXT NULL,
    seuil_occupation  REAL NOT NULL,
    actif             INT NOT NULL DEFAULT 1,
    CONSTRAINT ck_services_seuil CHECK (seuil_occupation BETWEEN 1 AND 100),
    CONSTRAINT ck_services_actif CHECK (actif IN (0, 1))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS lits (
    id_lit                INT AUTO_INCREMENT PRIMARY KEY,
    code_lit              VARCHAR(30) NOT NULL UNIQUE,
    id_service            INT NOT NULL,
    etat                  VARCHAR(20) NOT NULL DEFAULT 'Disponible',
    motif_indisponibilite VARCHAR(255) NULL,
    description           TEXT NULL,
    CONSTRAINT fk_lits_service FOREIGN KEY (id_service) REFERENCES services (id_service),
    CONSTRAINT ck_lits_etat CHECK (etat IN ('Disponible', 'Occupé', 'Indisponible'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS patients (
    id_patient     INT AUTO_INCREMENT PRIMARY KEY,
    code_patient   VARCHAR(30) NOT NULL UNIQUE,
    date_creation  DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS sejours (
    id_sejour       INT AUTO_INCREMENT PRIMARY KEY,
    id_patient      INT NOT NULL,
    id_service      INT NOT NULL,
    date_admission  DATETIME NOT NULL,
    date_sortie     DATETIME NULL,
    statut          VARCHAR(20) NOT NULL DEFAULT 'En cours',
    CONSTRAINT fk_sejours_patient FOREIGN KEY (id_patient) REFERENCES patients (id_patient),
    CONSTRAINT fk_sejours_service FOREIGN KEY (id_service) REFERENCES services (id_service),
    CONSTRAINT ck_sejours_statut CHECK (statut IN ('En cours', 'Terminé')),
    CONSTRAINT ck_sejours_dates CHECK (date_sortie IS NULL OR date_sortie > date_admission)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS mouvements (
    id_mouvement    INT AUTO_INCREMENT PRIMARY KEY,
    id_sejour       INT NOT NULL,
    id_lit          INT NOT NULL,
    date_debut      DATETIME NOT NULL,
    date_fin        DATETIME NULL,
    type_mouvement  VARCHAR(20) NOT NULL,
    CONSTRAINT fk_mouvements_sejour FOREIGN KEY (id_sejour) REFERENCES sejours (id_sejour),
    CONSTRAINT fk_mouvements_lit FOREIGN KEY (id_lit) REFERENCES lits (id_lit),
    CONSTRAINT ck_mouvements_type CHECK (type_mouvement IN ('Admission', 'Transfert', 'Sortie'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS indisponibilites (
    id_indisponibilite  INT AUTO_INCREMENT PRIMARY KEY,
    id_lit              INT NOT NULL,
    date_debut          DATETIME NOT NULL,
    date_fin            DATETIME NULL,
    motif               VARCHAR(255) NOT NULL,
    CONSTRAINT fk_indispo_lit FOREIGN KEY (id_lit) REFERENCES lits (id_lit)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS alertes (
    id_alerte         INT AUTO_INCREMENT PRIMARY KEY,
    id_service        INT NULL,
    type_alerte       VARCHAR(50) NOT NULL,
    description       TEXT NOT NULL,
    regle_declenchee  VARCHAR(255) NOT NULL,
    date_alerte       DATETIME NOT NULL,
    date_resolution   DATETIME NULL,
    CONSTRAINT fk_alertes_service FOREIGN KEY (id_service) REFERENCES services (id_service)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;