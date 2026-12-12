CREATE TABLE activity_areas (
    activity_id INTEGER NOT NULL REFERENCES activities (id),
    area_id INTEGER NOT NULL REFERENCES areas (id),
    PRIMARY KEY (activity_id, area_id)
);

CREATE TABLE completion_areas (
    completion_id INTEGER NOT NULL REFERENCES completions (id),
    area_id INTEGER NOT NULL REFERENCES areas (id),
    PRIMARY KEY (completion_id, area_id)
);
