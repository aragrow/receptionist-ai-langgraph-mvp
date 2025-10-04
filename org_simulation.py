from mesa import Agent, Model
import networkx as nx
import random
from collections import deque

# --- Agents ---

class OrgAgent(Agent):
    """Organizational agent: Receptionist, Functional, Coordinator, Worker."""
    def __init__(self, model, role, str_id, department=None):
        # Mesa 3.x: Agent only takes model as parameter, unique_id is auto-assigned
        super().__init__(model)
        self.role = role
        self.str_id = str_id  # Custom string identifier for routing
        self.department = department
        self.mailbox = deque()

    def step(self):
        print(f"  [{self.str_id}] Checking mailbox... ", end="")
        if self.mailbox:
            msg, sender_id = self.mailbox.popleft()
            print(f"✉️  Got message!")
            print(f"    └─ {self.str_id} ({self.role}) received '{msg}' from {sender_id}")
            # Example action: Functional SalesNew generates a message to Billing occasionally
            if self.str_id == "FuncSalesNew" and random.random() < 0.3:
                print(f"    └─ {self.str_id} is sending 'Request Invoice' to FuncBillingInv")
                self.model.send_message(self.str_id, "FuncBillingInv", "Request Invoice")
        else:
            print("(empty)")


class MessageAgent(Agent):
    """Represents a message moving along edges."""
    def __init__(self, model, path, content):
        # Mesa 3.x: Agent only takes model as parameter
        super().__init__(model)
        self.path = path
        self.step_index = 0
        self.content = content
        self.str_id = f"msg_{path[0]}_{path[-1]}"

    def step(self):
        current_pos = self.path[self.step_index]
        if self.step_index < len(self.path) - 1:
            next_pos = self.path[self.step_index + 1]
            print(f"  📬 Message '{self.content}' traveling: {current_pos} → {next_pos}")
            self.step_index += 1
        else:
            print(f"  📬 Message '{self.content}' arrived at destination: {current_pos}")
            receiver = self.model.get_agent_by_str_id(self.path[-1])
            if receiver:
                receiver.mailbox.append((self.content, self.path[0]))
                print(f"    └─ 📨 Delivered to {receiver.str_id}'s mailbox")
            self.model.remove_message_agent(self)


# --- Model ---

class OrgModel(Model):
    def __init__(self, seed=None):
        # Mesa 3.x: Must call super().__init__() with optional seed
        super().__init__(seed=seed)
        self.steps_count = 0
        self.agent_map = {}  # Maps string IDs to agents
        self.message_agents = []

        # --- Graph setup ---
        self.G = nx.Graph()

        # Level 1 Receptionist
        self.add_org_agent("L1", "Receptionist")

        # Level 2 Receptionists
        l2_roles = [("SalesL2", "Sales"), ("BillingL2", "Billing")]
        for uid, dept in l2_roles:
            self.add_org_agent(uid, "Receptionist L2", department=dept)

        # Functional Agents
        functionals = [
            ("FuncSalesNew", "Functional", "Sales"),
            ("FuncSalesCurr", "Functional", "Sales"),
            ("FuncBillingInv", "Functional", "Billing"),
            ("FuncBillingPay", "Functional", "Billing")
        ]
        for uid, role, dept in functionals:
            self.add_org_agent(uid, role, department=dept)

        # Coordinator
        self.add_org_agent("Coordinator", "Coordinator")

        # Workers
        workers = ["WorkerDB", "WorkerEmail", "WorkerAPI"]
        for w in workers:
            self.add_org_agent(w, "Worker")

        # --- Edges ---
        edges = [
            ("L1", "SalesL2"), ("L1", "BillingL2"), ("L1", "Coordinator"),
            ("SalesL2", "FuncSalesNew"), ("SalesL2", "FuncSalesCurr"), ("SalesL2", "Coordinator"),
            ("BillingL2", "FuncBillingInv"), ("BillingL2", "FuncBillingPay"), ("BillingL2", "Coordinator"),
            ("Coordinator", "WorkerDB"), ("Coordinator", "WorkerEmail"), ("Coordinator", "WorkerAPI")
        ]
        self.G.add_edges_from(edges)

        # Add external entry point
        external = OrgAgent(self, "External", "External")
        external.str_id = "External"
        self.agent_map["External"] = external
        self.G.add_node("External", agent=external)
        self.G.add_edge("External", "L1")

        # Start with a demo message from external
        self.send_message("External", "FuncBillingInv", "Initial Customer Request")
        self.steps_since_last_task = 0

    # --- Agent management ---
    def add_org_agent(self, str_id, role, department=None):
        agent = OrgAgent(self, role, str_id, department=department)
        self.agent_map[str_id] = agent
        self.G.add_node(str_id, agent=agent)
        return agent

    def get_agent_by_str_id(self, str_id):
        return self.agent_map.get(str_id)

    def remove_message_agent(self, agent):
        if agent in self.message_agents:
            self.message_agents.remove(agent)
            agent.remove()  # Properly remove from model

    # --- Step ---
    def step(self):
        print(f"\n  🔄 Model Step {self.steps_count + 1} Activities:")
        
        # Random task generation every 5 steps
        self.steps_since_last_task += 1
        if self.steps_since_last_task >= 5:
            self.generate_random_task()
            self.steps_since_last_task = 0

        # Step all organizational agents using AgentSet
        # Mesa 3.x: Use model.agents.do("step") for all agents
        print(f"\n  👥 Organizational Agents:")
        org_agents = [agent for agent in self.agent_map.values()]
        for agent in org_agents:
            agent.step()
        
        # Step message agents separately
        if self.message_agents:
            print(f"\n  📨 Messages in Transit ({len(self.message_agents)} active):")
            for agent in list(self.message_agents):
                agent.step()
        else:
            print(f"\n  📨 Messages in Transit: (none)")

        self.steps_count += 1

    # --- Message handling ---
    def send_message(self, sender_id, receiver_id, content):
        path = self.route_message(sender_id, receiver_id)
        print(f"    └─ 📤 Creating message route: {' → '.join(path)}")
        msg_agent = MessageAgent(self, path, content)
        self.message_agents.append(msg_agent)

    def route_message(self, sender_id, receiver_id):
        """Routing logic based on dumb agent rules."""
        sender = self.get_agent_by_str_id(sender_id)
        receiver = self.get_agent_by_str_id(receiver_id)

        # L1 sending
        if sender.role == "Receptionist" and sender_id == "L1":
            return nx.shortest_path(self.G, sender_id, receiver_id)

        # L2 → L2 via L1
        if sender.role == "Receptionist L2" and receiver.role == "Receptionist L2":
            return nx.shortest_path(self.G, sender_id, "L1") + nx.shortest_path(self.G, "L1", receiver_id)[1:]

        # Functional → Functional same dept via L2
        if sender.role == "Functional" and receiver.role == "Functional":
            if sender.department == receiver.department:
                l2 = [n for n, a in self.G.nodes(data="agent") if a.role=="Receptionist L2" and a.department==sender.department][0]
                return nx.shortest_path(self.G, sender_id, l2) + nx.shortest_path(self.G, l2, receiver_id)[1:]
            else:
                # Cross-department via L2 → L1 → L2 → target
                sender_l2 = [n for n,a in self.G.nodes(data="agent") if a.role=="Receptionist L2" and a.department==sender.department][0]
                receiver_l2 = [n for n,a in self.G.nodes(data="agent") if a.role=="Receptionist L2" and a.department==receiver.department][0]
                path = nx.shortest_path(self.G, sender_id, sender_l2)
                path += nx.shortest_path(self.G, sender_l2, "L1")[1:]
                path += nx.shortest_path(self.G, "L1", receiver_l2)[1:]
                path += nx.shortest_path(self.G, receiver_l2, receiver_id)[1:]
                return path

        # Default shortest path
        return nx.shortest_path(self.G, sender_id, receiver_id)

    def generate_random_task(self):
        functionals = [str_id for str_id, agent in self.agent_map.items() if agent.role=="Functional"]
        sender = random.choice(functionals)
        receiver = random.choice([f for f in functionals if f != sender])
        print(f"\n  🆕 Random Task Generator: {sender} → {receiver} ('Auto Task')")
        self.send_message(sender, receiver, "Auto Task")


# --- Run without visualization (console output only) ---
if __name__ == "__main__":
    model = OrgModel(seed=42)  # Optional seed for reproducibility
    
    print("Starting Organization Message Routing Simulation")
    print("=" * 50)
    
    for i in range(20):
        print(f"\n--- Step {i+1} ---")
        model.step()
    
    print("\n" + "=" * 50)
    print("Simulation complete!")