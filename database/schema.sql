-- Digital Land Acquisition and Compensation Management System
-- MySQL Database Schema

CREATE DATABASE IF NOT EXISTS digital_land_acquisition
    CHARACTER SET utf8mb4
    COLLATE utf8mb4_unicode_ci;

USE digital_land_acquisition;

-- 1. Users Table (Administrator, Government Official, Property Owner)
CREATE TABLE IF NOT EXISTS users (
    id INT AUTO_INCREMENT PRIMARY KEY,
    full_name VARCHAR(120) NOT NULL,
    username VARCHAR(60) NOT NULL UNIQUE,
    email VARCHAR(120) NOT NULL UNIQUE,
    phone VARCHAR(20) NULL,
    password_hash VARCHAR(255) NOT NULL,
    role ENUM('admin', 'official', 'owner') NOT NULL DEFAULT 'owner',
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB;

-- 2. Acquisition Projects Table
CREATE TABLE IF NOT EXISTS acquisition_projects (
    id INT AUTO_INCREMENT PRIMARY KEY,
    project_name VARCHAR(150) NOT NULL UNIQUE,
    project_description TEXT NOT NULL,
    location VARCHAR(150) NOT NULL,
    project_date DATE NOT NULL,
    created_by INT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT fk_projects_created_by
        FOREIGN KEY (created_by) REFERENCES users(id)
        ON DELETE SET NULL
) ENGINE=InnoDB;

-- 3. Land Records Table
CREATE TABLE IF NOT EXISTS land_records (
    id INT AUTO_INCREMENT PRIMARY KEY,
    survey_number VARCHAR(60) NOT NULL,
    land_area DECIMAL(10, 2) NOT NULL,
    area_unit VARCHAR(30) NOT NULL DEFAULT 'Acres',
    village VARCHAR(100) NOT NULL,
    taluk VARCHAR(100) NOT NULL,
    district VARCHAR(100) NOT NULL,
    owner_name VARCHAR(120) NOT NULL,
    contact_details VARCHAR(150) NOT NULL,
    owner_user_id INT NULL,
    project_id INT NOT NULL,
    verification_status ENUM('Pending', 'Verified', 'Rejected') NOT NULL DEFAULT 'Pending',
    verification_remarks TEXT NULL,
    verified_by INT NULL,
    verified_at DATETIME NULL,
    case_status ENUM('Notification', 'Verification', 'Assessment', 'Compensation') NOT NULL DEFAULT 'Notification',
    created_by INT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    UNIQUE KEY uq_survey_village_project (survey_number, village, project_id),
    CONSTRAINT fk_land_owner_user
        FOREIGN KEY (owner_user_id) REFERENCES users(id)
        ON DELETE SET NULL,
    CONSTRAINT fk_land_project
        FOREIGN KEY (project_id) REFERENCES acquisition_projects(id)
        ON DELETE RESTRICT,
    CONSTRAINT fk_land_verified_by
        FOREIGN KEY (verified_by) REFERENCES users(id)
        ON DELETE SET NULL,
    CONSTRAINT fk_land_created_by
        FOREIGN KEY (created_by) REFERENCES users(id)
        ON DELETE SET NULL
) ENGINE=InnoDB;

-- 4. Compensation Table
CREATE TABLE IF NOT EXISTS compensation (
    id INT AUTO_INCREMENT PRIMARY KEY,
    land_record_id INT NOT NULL UNIQUE,
    estimated_amount DECIMAL(14, 2) NOT NULL,
    approved_amount DECIMAL(14, 2) NULL,
    assessment_date DATE NOT NULL,
    remarks TEXT NULL,
    assessed_by INT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT fk_comp_land_record
        FOREIGN KEY (land_record_id) REFERENCES land_records(id)
        ON DELETE CASCADE,
    CONSTRAINT fk_comp_assessed_by
        FOREIGN KEY (assessed_by) REFERENCES users(id)
        ON DELETE SET NULL
) ENGINE=InnoDB;

-- 5. Objections Table
CREATE TABLE IF NOT EXISTS objections (
    id INT AUTO_INCREMENT PRIMARY KEY,
    land_record_id INT NOT NULL,
    submitted_by INT NOT NULL,
    description TEXT NOT NULL,
    submission_date DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    status ENUM('Pending', 'Under Review', 'Resolved', 'Rejected') NOT NULL DEFAULT 'Pending',
    official_response TEXT NULL,
    reviewed_by INT NULL,
    reviewed_at DATETIME NULL,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT fk_obj_land_record
        FOREIGN KEY (land_record_id) REFERENCES land_records(id)
        ON DELETE CASCADE,
    CONSTRAINT fk_obj_submitted_by
        FOREIGN KEY (submitted_by) REFERENCES users(id)
        ON DELETE CASCADE,
    CONSTRAINT fk_obj_reviewed_by
        FOREIGN KEY (reviewed_by) REFERENCES users(id)
        ON DELETE SET NULL
) ENGINE=InnoDB;

-- 6. Case Status History Table
CREATE TABLE IF NOT EXISTS case_status_history (
    id INT AUTO_INCREMENT PRIMARY KEY,
    land_record_id INT NOT NULL,
    previous_status ENUM('Notification', 'Verification', 'Assessment', 'Compensation') NULL,
    new_status ENUM('Notification', 'Verification', 'Assessment', 'Compensation') NOT NULL,
    remarks TEXT NULL,
    updated_by INT NULL,
    changed_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_history_land_record
        FOREIGN KEY (land_record_id) REFERENCES land_records(id)
        ON DELETE CASCADE,
    CONSTRAINT fk_history_updated_by
        FOREIGN KEY (updated_by) REFERENCES users(id)
        ON DELETE SET NULL
) ENGINE=InnoDB;
