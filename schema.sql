DROP DATABASE IF EXISTS blinkit_ops;
CREATE DATABASE blinkit_ops;
USE blinkit_ops;

CREATE TABLE clusters (
    cluster_id INT AUTO_INCREMENT PRIMARY KEY,
    cluster_name VARCHAR(40) NOT NULL,
    city VARCHAR(20) NOT NULL
);

CREATE TABLE dark_stores (
    store_id INT AUTO_INCREMENT PRIMARY KEY,
    store_name VARCHAR(40) NOT NULL,
    cluster_id INT NULL,
    pickers_on_shift INT NOT NULL,
    FOREIGN KEY (cluster_id) REFERENCES clusters (cluster_id)
        ON UPDATE CASCADE ON DELETE SET NULL
);

CREATE TABLE categories (
    category_id INT AUTO_INCREMENT PRIMARY KEY,
    category_name VARCHAR(40) NOT NULL
);

CREATE TABLE orders (
    order_id INT AUTO_INCREMENT PRIMARY KEY,
    store_id INT NULL,
    category_id INT NULL,
    order_week INT NOT NULL,
    order_hour INT NOT NULL,
    day_part VARCHAR(12) NOT NULL,
    pick_minutes INT NOT NULL,
    ride_minutes INT NOT NULL,
    delivery_minutes INT NOT NULL,
    within_10_min INT NOT NULL,
    order_value_inr INT NOT NULL,
    FOREIGN KEY (store_id) REFERENCES dark_stores (store_id)
        ON UPDATE CASCADE ON DELETE SET NULL,
    FOREIGN KEY (category_id) REFERENCES categories (category_id)
        ON UPDATE CASCADE ON DELETE SET NULL
);
