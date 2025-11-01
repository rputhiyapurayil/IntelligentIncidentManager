# Database initialization script

-- Create database if not exists
CREATE DATABASE IF NOT EXISTS incident_manager;

-- Use the database
\c incident_manager;

-- Create incidents table
CREATE TABLE IF NOT EXISTS incidents (
    id SERIAL PRIMARY KEY,
    sys_id VARCHAR(50) UNIQUE,
    title VARCHAR(500) NOT NULL,
    description TEXT,
    severity VARCHAR(20) NOT NULL,
    status VARCHAR(20) DEFAULT 'new',
    category VARCHAR(50),
    subcategory VARCHAR(50),
    source_system VARCHAR(50) NOT NULL,
    source_id VARCHAR(100),
    assignment_group VARCHAR(100),
    assigned_to VARCHAR(100),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    resolved_at TIMESTAMP,
    ai_analyzed BOOLEAN DEFAULT FALSE,
    ai_confidence FLOAT,
    root_cause TEXT,
    fix_suggestions TEXT,
    raw_data JSONB
);

-- Create incident_analyses table
CREATE TABLE IF NOT EXISTS incident_analyses (
    id SERIAL PRIMARY KEY,
    incident_id INTEGER REFERENCES incidents(id),
    analysis_type VARCHAR(50) NOT NULL,
    analysis_data JSONB NOT NULL,
    confidence_score FLOAT,
    model_used VARCHAR(100),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Create incident_correlations table
CREATE TABLE IF NOT EXISTS incident_correlations (
    id SERIAL PRIMARY KEY,
    incident_id INTEGER REFERENCES incidents(id),
    correlated_incident_id INTEGER REFERENCES incidents(id),
    correlation_type VARCHAR(50),
    correlation_score FLOAT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Create indexes
CREATE INDEX IF NOT EXISTS idx_incidents_sys_id ON incidents(sys_id);
CREATE INDEX IF NOT EXISTS idx_incidents_status ON incidents(status);
CREATE INDEX IF NOT EXISTS idx_incidents_severity ON incidents(severity);
CREATE INDEX IF NOT EXISTS idx_incidents_source_system ON incidents(source_system);
CREATE INDEX IF NOT EXISTS idx_incidents_created_at ON incidents(created_at);
CREATE INDEX IF NOT EXISTS idx_incident_analyses_incident_id ON incident_analyses(incident_id);
CREATE INDEX IF NOT EXISTS idx_incident_correlations_incident_id ON incident_correlations(incident_id);

-- Create updated_at trigger function
CREATE OR REPLACE FUNCTION update_updated_at_column()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = CURRENT_TIMESTAMP;
    RETURN NEW;
END;
$$ language 'plpgsql';

-- Create trigger for incidents table
DROP TRIGGER IF EXISTS update_incidents_updated_at ON incidents;
CREATE TRIGGER update_incidents_updated_at
    BEFORE UPDATE ON incidents
    FOR EACH ROW
    EXECUTE FUNCTION update_updated_at_column();

-- Insert sample data (optional)
INSERT INTO incidents (title, description, severity, source_system, source_id) VALUES
('Sample Incident 1', 'This is a sample incident for testing', 'medium', 'manual', 'sample-001'),
('Sample Incident 2', 'Another sample incident', 'high', 'manual', 'sample-002')
ON CONFLICT DO NOTHING;
