# Bristol-regional-food-network


## About 

The Bristol Regional Food Network is a digital marketplace concept designed to connect local food producers with customers, community organisations, and independent businesses. We are creating it to make it easier for people to find and buy local food, while helping producers manage their products and orders. The project also aims to support seasonal produce, reduce food waste, and strengthen Bristol’s local food community.

## The problem 

It can be difficult for people and organisations to find and buy food from local producers, while producers may find it challenging to manage products and orders across different customers. This project aims to bring them together through one digital marketplace, making local food easier to discover and order. It also aims to encourage seasonal food choices and help reduce food waste.

## Goals

- Make it easier for customers to find and buy food from local producers.
  
- Show customers clear product information and up-to-date availability.
  
- Help producers manage their product listings, stock, and orders.
  
- Make it easier to arrange order collection or delivery.
  
- Provide clear order confirmations and notifications for customers and producers.
  
- Plan for payment processing and clear payment allocations to producers.
  
- Encourage people to choose seasonal, locally produced food.
  
- Help reduce food waste and support Bristol’s local food community.


## Who is this project for 

- Local food producers who want to promote their products and manage orders

- Bristol residents and households looking for fresh, locally produced food.

- Community organisations and independent businesses looking for local suppliers.


## Proposed services 

- A searchable marketplace for local producers and their products

- Product listings with descriptions, prices and availability

- Online ordering and order updates for customers and producers

- Tools for producers to manage products, stock and orders.

- Options to arrange collection or delivery.

## Project files 

- READ.md - Describes the project, its goals, and current plans.

- SR_Model.txt - A model showing how the marketplace handles orders, product availability, payments and producer payments.

- Combined Model.txt - Combined version of the marketplace model, showing its main parts and how they connect.

- I* SD model (easy read).txt – Easier-to-read model showing customers, producers, the marketplace, and payment services.

- I* SD model (official layout).txt – The same model in its official layout.

## Project status 

- Idea: Completed 
- Research: Completed 
- Planning: Completed 
- Development: In progress 
- Completed: No

## Involvement team 

- Ollie C - Product Leader
- Harry - Scrum Master
- Max - Developer 
- Ollie - Developer
- Aron - Developer

## Setup

### 1. Clone the repository

```bash
git clone https://github.com/Aaron-Antal-Bento/bristol-regional-food-network.git
cd bristol-regional-food-network
```

### 2. Set up the Python environment

```bash
cd python
python -m venv .venv
```

On Windows, use Git Bash for these setup steps and the worker command below
(the worker command uses Bash). In Git Bash, activate the virtual environment
with:

```bash
source .venv/Scripts/activate
```

On macOS/Linux, use `source .venv/bin/activate` in your terminal. After
activating the environment on either platform, install the requirements:

```bash
pip install -r requirements.txt
```

### 3. Create the local database

From the `python` directory, run:

```bash
python database/create_marketplace_db.py
```

This creates `python/database/bristol_regional_food_network_db.sqlite` and populates it with sample marketplace data. The generator replaces the database file if it already exists.

We used SQLite because it is lightweight and stores the project data in a local
file, so setup does not require installing or running a separate database
server. This suits a simple project demonstration; it is not intended as a
production database for a concurrent, multi-user service.

### 4. Configure the Camunda API connection

Get your API credentials from Camunda Console: open your cluster, go to its **API** tab, and create a new client with the **Orchestration Cluster API** scope. Download the **Env Vars** credentials (should be a `.sh` file), and save it securely (it is only shown once).

Put the `.sh` file in the `python` directory; the worker instructions use the name `DESD-GP6-env.sh` by default. Do not commit the file or its credentials to GitHub. See [Camunda's API client documentation](https://docs.camunda.io/docs/8.9/components/console/manage-clusters/manage-api-clients/)for details.

### 5. Start the workers

From the `python` directory, follow the **Load the SaaS credentials and run the
worker** command in [python/README.md](python/README.md). Run it in the same
Bash terminal where you activated the virtual environment and configured the
Camunda connection. The workers will stay running while they wait for jobs;
press Ctrl+C to stop them.

## Management 

 Sprint 0 
 
- form groups of 4-5 students
- review and analyse the case study
- establish communication channels and regular meeting arrangements
- establish the GitHub or GitLab repository
- select an appropriate project management approach/platform
- identify initial roles and responsibilities
- begin stakeholder analysis
- establish an initial product backlog
- identify candidate major functionalities

Sprint 1

- a strategic BPMN model representing the enterprise
- analysis of major business processes and organisational responsibilities
- identification and scoping of the two candidate major functionalities
- an initial product backlog and sprint plan
- effective use of the GitHub/GitLab repository
- clear evidence of group activity and contribution

Sprint 2

- completed i* Strategic Dependency (SD) model
- completed i* Strategic Rationale (SR) model
- two detailed operational BPMN models for the agreed major functionalities
- clear traceability between i*, strategic BPMN and operational BPMN
- initial executable Camunda processes
- Camunda user tasks and Forms
- initial service-task implementation where appropriate
- process variables, gateways and business logic
- continued iterative development evidenced through GitHub/GitLab

Sprint 3

- completed end-to-end execution of both operational processes in Camunda
- effective Camunda Forms and user interaction
- service tasks and automated business logic
- service, interface and process integration
- process variables and data flow
- alternative and exception flows where applicable
- interaction with relevant users, components and external services
- consistency between i*, strategic BPMN, operational BPMN and implementation
- readiness of Task 1 components for integration into Task 2
- relevant legal, ethical, social and professional considerations
- a complete and auditable GitHub/GitLab repository




